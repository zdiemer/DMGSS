"""Original ROM/ZIP data tests: uploads never execute cartridge instructions."""
import base64
import io
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import zipfile

import test_converter
from convert import ConversionError, convert, read_source
from server import sample_rom


def archive(entries, compression=zipfile.ZIP_DEFLATED):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', compression=compression) as z:
        for name, data in entries:
            z.writestr(name, data)
    return out.getvalue()


class ArchiveTests(unittest.TestCase):
    def test_cli_reads_large_zip_without_truncating_it(self):
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder) / 'large.zip', Path(folder) / 'game.html'
            source.write_bytes(archive([('demo.gb', sample_rom()), ('extra', bytes(1024*1024))], zipfile.ZIP_STORED))
            result = subprocess.run([sys.executable, 'tools/convert.py', str(source), '-o', str(output)], capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('demo.gb', output.read_text())
            self.assertNotIn('action="/convert/"', output.read_text())

    def test_selected_cartridge_not_archive_is_embedded_and_fingerprinted(self):
        rom = sample_rom()
        data = archive([('docs/readme.txt', b'x' * 1000000), ('nested/DEMO.GB', rom),
                        ('__MACOSX/._DEMO.GB', b'not a ROM')])
        page = convert(data, 'demo.zip', online=True)
        self.assertIn('name="name" value="DEMO.GB"', page)
        self.assertIn('name="payload" value="' + base64.urlsafe_b64encode(rom).decode() + '"', page)
        self.assertNotIn(base64.urlsafe_b64encode(data).decode(), page)
        self.assertEqual(read_source(io.BytesIO(data), 'without-extension', 'gb'), (rom, 'DEMO.GB'))

    def test_large_archive_ignores_unrelated_files_and_paths_never_extract(self):
        data = archive([('unused.bin', bytes(2 * 1024 * 1024)), ('../../cart.gb', sample_rom())], zipfile.ZIP_STORED)
        self.assertGreater(len(data), 196608)
        original = zipfile.ZipFile.open
        opened = []
        def spy(z, member, *args, **kwargs):
            opened.append(member.filename)
            return original(z, member, *args, **kwargs)
        with patch.object(zipfile.ZipFile, 'open', spy), patch.object(zipfile.ZipFile, 'extract', side_effect=AssertionError):
            self.assertEqual(read_source(io.BytesIO(data), 'large.zip', 'gb'), (sample_rom(), 'cart.gb'))
        self.assertEqual(opened, ['../../cart.gb'])

    def test_ambiguous_empty_encrypted_symlink_corrupt_archives_are_rejected(self):
        link = zipfile.ZipInfo('cart.gb'); link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        bad = [archive([]), archive([('readme.txt', b'text')]),
               archive([('a.gb', sample_rom()), ('b.gb', sample_rom())]),
               archive([(link, b'../elsewhere')]), b'PK\x03\x04broken',
               archive([('a.gb', sample_rom())])[:-12]]
        encrypted = bytearray(archive([('a.gb', sample_rom())]))
        central = encrypted.index(b'PK\x01\x02')
        encrypted[central+8] |= 1
        bad.append(encrypted)
        corrupt = bytearray(archive([('a.gb', sample_rom())], zipfile.ZIP_STORED))
        name_len, extra_len = struct.unpack_from('<HH', corrupt, 26)
        corrupt[30 + name_len + extra_len + 1000] ^= 1
        bad.append(corrupt)
        for data in bad:
            with self.subTest(size=len(data)), self.assertRaises(ConversionError):
                read_source(data, 'bad.zip', 'gb')

    def test_unsupported_large_cartridge_is_rejected_before_full_read(self):
        data = bytearray(4194304); data[0x147:0x14A] = bytes([1,7,0])
        class HeaderOnly(io.BytesIO):
            def read(self, size=-1):
                if size < 0 or size > 0x150:
                    raise AssertionError('Unsupported hardware should not read the full image')
                return super().read(size)
        with self.assertRaisesRegex(ConversionError, 'hardware limitation'):
            read_source(HeaderOnly(data), 'large.gb', 'gb')

    def test_pk_prefix_in_a_valid_plain_cartridge_is_not_an_archive(self):
        data = bytearray(sample_rom()); data[:4] = b'PK00'
        self.assertEqual(read_source(data, 'plain.gb', 'gb')[0], data)


class UploadTests(unittest.TestCase):
    # Reuse request builders, not the other suite's test methods.
    request = test_converter.ServerTests.request
    multipart = test_converter.ServerTests.multipart

    def test_large_upload_is_read_in_chunks_and_temporary_file_closes(self):
        data = archive([('cart.gb', sample_rom()), ('extra.bin', bytes(2 * 1024 * 1024))], zipfile.ZIP_STORED)
        body = self.multipart([('rom', data, 'large.zip'), ('format', b'gb', None)])
        class ChunkedInput(io.BytesIO):
            def read(self, size=-1):
                if size < 0 or size > 65536:
                    raise AssertionError('File upload must be streamed')
                return super().read(min(size, 4093))
        opened = []
        original = tempfile.TemporaryFile
        def track(**kwargs):
            file = original(**kwargs); opened.append(file); return file
        def check(source, *args, **kwargs):
            self.assertEqual(read_source(source, 'large.zip', 'gb')[0], sample_rom())
            return '<html>OK</html>'
        with patch('server.tempfile.TemporaryFile', track), patch('server.convert', side_effect=check):
            response = self.request(body, 'multipart/form-data; boundary=test-boundary',
                                    **{'wsgi.input': ChunkedInput(body)})
        self.assertEqual(response['status'], '200 OK')
        self.assertTrue(opened)
        self.assertTrue(all(file.closed for file in opened))

    def test_failure_and_incomplete_multipart_close_every_file(self):
        body = self.multipart([('rom', sample_rom(), 'cart.gb')])
        for payload in (body, body[:-30]):
            opened = []
            original = tempfile.TemporaryFile
            def track(**kwargs):
                file = original(**kwargs); opened.append(file); return file
            with patch('server.tempfile.TemporaryFile', track), patch('server.convert', side_effect=ConversionError('test failure')):
                response = self.request(payload, 'multipart/form-data; boundary=test-boundary')
            self.assertTrue(response['status'].startswith('400'))
            self.assertTrue(opened)
            self.assertTrue(all(file.closed for file in opened))

    def test_chunked_wsgi_upload_without_content_length(self):
        body = self.multipart([('rom', sample_rom(), 'cart.gb')])
        with patch('server.convert', return_value='<html>OK</html>'):
            response = self.request(body, 'multipart/form-data; boundary=test-boundary',
                                    CONTENT_LENGTH='', **{'wsgi.input_terminated': True})
        self.assertEqual(response['status'], '200 OK')

    def test_duplicates_between_file_and_text_fields_are_rejected(self):
        for parts in ([('mode', b'gb', None), ('mode', b'data', 'x')],
                      [('rom', b'text', None), ('rom', sample_rom(), 'x.gb')],
                      [('rom', sample_rom(), 'a.gb'), ('rom', sample_rom(), 'b.gb')]):
            response = self.request(self.multipart(parts), 'multipart/form-data; boundary=test-boundary')
            self.assertTrue(response['status'].startswith('400'))

    def test_storage_exhaustion_returns_actionable_error(self):
        body = self.multipart([('rom', sample_rom(), 'cart.gb')])
        with patch('server.tempfile.TemporaryFile', side_effect=OSError('No space left')):
            response = self.request(body, 'multipart/form-data; boundary=test-boundary')
        self.assertTrue(response['status'].startswith('503'))
        self.assertIn(b'offline converter', response['body'])
