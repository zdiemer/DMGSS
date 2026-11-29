"""Streaming upload converter; native HTML forms are its only browser client."""
import base64
import binascii
from contextlib import contextmanager, ExitStack
import html
from pathlib import Path
import tempfile
from urllib.parse import parse_qs, urlsplit

from werkzeug.exceptions import HTTPException
from werkzeug.formparser import parse_form_data
from werkzeug.wsgi import get_input_stream

from build import ROOT
from convert import ConversionError, convert
from cpu import stack_rom
from dense_rom import sample_rom as dense_sample_rom
from mbc1 import sample_rom as mbc1_sample_rom
from work_ram import sample_rom as ram_sample_rom

CSP = "default-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; script-src 'none'; connect-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"


def sample_rom():
    # Original demo, relocated behind the cartridge header. No Nintendo logo
    # or boot ROM is included; our CPU starts directly at 0100.
    data = bytearray(32768)
    data[0x100:0x103] = bytes([0xC3, 0x50, 1])
    program = stack_rom()
    for offset in (7, 26):  # CALL operands inside the original Stack lab.
        program[offset] += 0x50
    data[0x150:0x150 + len(program)] = bytes(program)
    data[0x134:0x13F] = b'DMGSS STACK'
    data[0x14D] = (-sum(data[0x134:0x14D]) - 25) % 256
    return bytes(data)


def form_page(error=None):
    page = (ROOT / 'src/converter.html').read_text()
    message = '<div class="error" role="alert"><strong>Conversion failed</strong><p>' + html.escape(error) + '</p></div>' if error else ''
    return page.replace('<!-- ERROR -->', message).encode()


@contextmanager
def fields_from_request(environ):
    if not environ.get('wsgi.input_terminated'):
        try:
            length = int(environ.get('CONTENT_LENGTH', ''))
        except ValueError:
            raise ConversionError('A Content-Length header is required.')
        if length <= 0:
            raise ConversionError('Choose a non-empty ROM file.')
    content_type = environ.get('CONTENT_TYPE', '')
    if len(content_type) > 256 or '\r' in content_type or '\n' in content_type:
        raise ConversionError('Invalid upload encoding.')
    if content_type.split(';', 1)[0].strip().lower() == 'application/x-www-form-urlencoded':
        try:
            body = get_input_stream(environ).read()
            parsed = parse_qs(body.decode('ascii'), keep_blank_values=True, max_num_fields=7, strict_parsing=True)
            if any(len(v) != 1 for v in parsed.values()):
                raise ValueError()
            fields = {k: v[0].encode('utf-8') for k, v in parsed.items()}
        except (ValueError, UnicodeError, HTTPException):
            raise ConversionError('Invalid reset form.')
        yield fields, None
        return
    if content_type.split(';', 1)[0].strip().lower() != 'multipart/form-data':
        raise ConversionError('Use the ROM upload form.')
    # Stream file parts to anonymous request-local files, including ZIP archives.
    # Close every file even if parsing or conversion fails partway through.
    with ExitStack() as resources:
        def stream_factory(**kwargs):
            return resources.enter_context(tempfile.TemporaryFile(prefix='dmgss-upload-'))
        try:
            _, form, files = parse_form_data(environ, stream_factory=stream_factory,
                max_content_length=None, max_form_memory_size=262144, max_form_parts=6, silent=False)
        except (ValueError, HTTPException):
            raise ConversionError('Malformed upload, incomplete body, or excessive form metadata.')
        fields, filename = {}, None
        for is_file, entries in ((False, form), (True, files)):
            for name, values in entries.lists():
                if not name or name in fields or len(values) != 1:
                    raise ConversionError('Malformed or duplicate upload field.')
                if is_file:
                    file = values[0]
                    if name != 'rom' or filename is not None:
                        raise ConversionError('Choose one ROM file.')
                    if file.headers.get('Content-Transfer-Encoding'):
                        raise ConversionError('Encoded file parts are not supported.')
                    fields[name], filename = file.stream, file.filename
                elif name == 'rom':
                    raise ConversionError('Choose one ROM file.')
                else:
                    fields[name] = values[0].encode('utf-8')
        yield fields, filename


def application(environ, start_response):
    def respond(status, body, kind='text/html; charset=utf-8', extra=()):
        start_response(status, [('Content-Type', kind), ('Content-Length', str(len(body))),
            ('Content-Security-Policy', CSP), ('X-Content-Type-Options', 'nosniff'),
            ('Referrer-Policy', 'same-origin'), ('Cache-Control', 'no-store'), *extra])
        return [] if environ.get('REQUEST_METHOD') == 'HEAD' else [body]
    path, method = environ.get('PATH_INFO', '/'), environ.get('REQUEST_METHOD', 'GET')
    if path == '/healthz' and method in ('GET', 'HEAD'):
        return respond('200 OK', b'ok\n', 'text/plain')
    if path == '/convert/sample.gb' and method in ('GET', 'HEAD'):
        return respond('200 OK', sample_rom(), 'application/octet-stream', [('Content-Disposition', 'attachment; filename="dmgss-stack.gb"')])
    if path == '/convert/ram.gb' and method in ('GET', 'HEAD'):
        return respond('200 OK', ram_sample_rom(), 'application/octet-stream', [('Content-Disposition', 'attachment; filename="dmgss-ram.gb"')])
    if path == '/convert/mbc1.gb' and method in ('GET', 'HEAD'):
        return respond('200 OK', mbc1_sample_rom(), 'application/octet-stream', [('Content-Disposition', 'attachment; filename="dmgss-mbc1.gb"')])
    if path == '/convert/dense.gb' and method in ('GET', 'HEAD'):
        return respond('200 OK', dense_sample_rom(), 'application/octet-stream', [('Content-Disposition', 'attachment; filename="dmgss-dense.gb"')])
    if path == '/convert/' and method in ('GET', 'HEAD'):
        return respond('200 OK', form_page())
    if path == '/convert/' and method == 'POST':
        origin = environ.get('HTTP_ORIGIN')
        try:
            permitted = not origin or (urlsplit(origin).netloc == environ.get('HTTP_HOST') and urlsplit(origin).scheme in ('http', 'https'))
        except ValueError:
            permitted = False
        if not permitted:
            return respond('403 Forbidden', form_page('Submit from this site’s upload form.'))
        try:
            with fields_from_request(environ) as (fields, filename):
                if set(fields) - {'rom', 'payload', 'name', 'format', 'mode', 'display', 'startup', 'delivery'}:
                    raise ConversionError('Unexpected form field.')
                if ('rom' in fields) == ('payload' in fields):
                    raise ConversionError('Choose one ROM file.')
                if 'payload' in fields:
                    data = base64.b64decode(fields['payload'], altchars=b'-_', validate=True)
                    filename = fields.get('name', b'Imported cartridge').decode('utf-8')
                else:
                    data = fields['rom']
                if not data or not filename:
                    raise ConversionError('Choose a non-empty ROM file.')
                format = fields.get('format', b'gb').decode('ascii')
                mode = fields.get('mode', b'portable').decode('ascii')
                display = fields.get('display', b'registers').decode('ascii')
                delivery = fields.get('delivery', b'open').decode('ascii')
                startup = fields.get('startup', b'diagnostic').decode('ascii')
                if delivery not in ('open', 'download'):
                    raise ConversionError('Choose Convert & run or Download HTML.')
                page = convert(data, filename, format, mode, online=delivery == 'open', display=display, startup=startup)
        except (ConversionError, UnicodeError, binascii.Error) as error:
            message = str(error) if isinstance(error, ConversionError) else 'Invalid file or form encoding.'
            return respond('400 Bad Request', form_page(message))
        except OSError:
            return respond('503 Service Unavailable', form_page('Temporary conversion storage is unavailable. Try again or use the offline converter.'))
        headers = [('Content-Disposition', 'attachment; filename="dmgss-cartridge.html"')] if delivery == 'download' else []
        return respond('200 OK', page.encode(), extra=headers)
    if method not in ('GET', 'HEAD'):
        return respond('405 Method Not Allowed', b'Method not allowed', 'text/plain', [('Allow', 'GET, HEAD')])
    # Local development/CI serves static files here. Production nginx handles
    # these routes; only /convert/ is proxied to this worker.
    root = (ROOT / 'dist').resolve()
    requested = root / path.lstrip('/')
    if path.endswith('/'):
        requested /= 'index.html'
    try:
        requested = requested.resolve()
    except (OSError, ValueError):
        return respond('404 Not Found', b'Not found', 'text/plain')
    if root in requested.parents and requested.suffix in ('.html', '.css') and requested.is_file():
        kind = 'text/css; charset=utf-8' if requested.suffix == '.css' else 'text/html; charset=utf-8'
        return respond('200 OK', requested.read_bytes(), kind)
    return respond('404 Not Found', b'Not found', 'text/plain')
