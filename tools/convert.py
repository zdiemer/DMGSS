#!/usr/bin/env python3
"""Convert a ROM to one script-free HTML document; never emulate its program."""
import argparse
import base64
import hashlib
import html
import io
import lzma
import zlib
from pathlib import Path
import re
import tempfile
import stat
import zipfile

from rom import ROM
from startup import STARTUPS, NOTES as STARTUP_NOTES, dmg_registers
from build import build, build_automatic, build_checkpoint
from background import install as install_background

MAX_RAW = 4096
MODES = {'portable': 'Compatible · 128 instructions', 'automatic': 'Automatic continuation',
         'checkpoint': 'Manual checkpoints', 'streaming': 'Streaming · one instruction per commit'}
CAVEAT = ('Conversion uses Python outside the browser. The generated page executes CPU and memory '
          'transitions in HTML/CSS only: no JavaScript, WebAssembly, server emulation or precomputed trace.')
LIMITS = ('Experimental CPU and peripheral timing: 243 unprefixed and 256 CB-prefixed instructions, 8 KiB RAM C000–DFFF (C000–DDFF mirrored at E000–FDFF), HRAM FF80–FFFE, 160-byte OAM FE00–FE9F, unused FEA0–FEFF bus (zero reads/ignored writes outside DMA) and 8 KiB VRAM 8000–9FFF (optional 160×144 background memory view). '
          'Instruction durations, software interrupts and DIV/TIMA/TMA/TAC timer interrupts and disconnected SB/SC serial transfers are supported; LCDC/STAT/LY/LYC, VBlank and STAT interrupts use fixed-duration scanlines. BGP (FF47) stores the four background shade mappings; the views apply them in CSS. OBP0/OBP1 (FF48–FF49) retain sprite palettes; OAM DMA copies 160 bytes from mapped ROM/RAM with startup/restart delay and retained progress. CPU access during DMA supports HRAM, FF46 and blocked OAM; other bus conflicts trap. The memory view composes sprites with DMG size, flip, palette and priority rules. OAM is currently accessible regardless of LCD mode. SCX/SCY, both background maps and a WY/WX window overlay are supported as committed-memory views. Automatic and Streaming users pause to inspect the background. APU power, register masks, DAC/trigger status, length counters and pulse-1 sweep are supported; no waveform, envelope output, mixer or audible output. Active wave-RAM accesses trap pending their DMG timing. No boot ROM, scanline pixel capture, window line counter or WX boundary quirks, cable peer or audio. JOYP selection and press interrupts are supported; continuation modes sample native toggle buttons at completed batch boundaries, while Compatible mode has no live controls. MBC1 banking supports 32 KiB–2 MiB and 8/32 KiB cartridge RAM, including upper-bank selection and mode 1. ROMs above 512 KiB allow only 8 KiB RAM. Battery saves last only in this page: reset or closing it loses them. Disabled cartridge RAM reads FF (an open-bus approximation); writes are ignored. MBC1M wiring is unsupported. Bus timing and serial clock phase are approximate. A serial byte needs multiple batches; the monitor keeps the last 16 completed bytes. '
          'Unsupported instructions and unmapped accesses trap. Import does not imply game compatibility.')


class ConversionError(ValueError):
    pass


def validate_header(header, length):
    if length < 0x150 or len(header) < 0x150:
        raise ConversionError('Game Boy image is missing its cartridge header.')
    if header[0x147] not in (0, 1, 2, 3):
        raise ConversionError('Only ROM ONLY (type 00) and MBC1 (types 01–03) are supported.')
    if header[0x147] in (0, 1) and header[0x149] != 0:
        raise ConversionError('This cartridge type must declare no external RAM.')
    if header[0x147] in (2, 3) and header[0x149] not in (2, 3):
        raise ConversionError('MBC1 RAM cartridges must declare 8 or 32 KiB of external RAM.')
    if header[0x148] not in range(7):
        raise ConversionError('This ROM size is not supported by MBC1 (32 KiB–2 MiB). This is a hardware limitation, not an upload limit.')
    if length != 32768 << header[0x148]:
        raise ConversionError('ROM length must match its cartridge header.')
    if header[0x147] == 0 and header[0x148] != 0:
        raise ConversionError('ROM ONLY cartridges must be 32 KiB; larger images require MBC1.')
    if header[0x148] >= 5 and header[0x149] == 3:
        raise ConversionError('MBC1 wiring at 1/2 MiB ROM supports only 8 KiB cartridge RAM.')
    if header[0x143] & 0xC0 == 0xC0:
        raise ConversionError('Game Boy Color-only cartridges are not supported.')


def read_source(source, name, format):
    """Read one cartridge, without extracting archive paths or unused members.

    File uploads and CLI inputs are seekable streams. Validate the cartridge's
    hardware and declared length before reading/decompressing its full contents.
    Archive size is independent of cartridge size: unrelated files stay packed.
    """
    if isinstance(source, (bytes, bytearray)):
        source = io.BytesIO(source)
    source.seek(0, 2)
    length = source.tell()
    source.seek(0)
    magic = source.read(4)
    source.seek(0)
    if format == 'gb' and (str(name).lower().endswith('.zip') or (magic.startswith(b'PK') and zipfile.is_zipfile(source))):
        try:
            with zipfile.ZipFile(source) as archive:
                candidates = [entry for entry in archive.infolist()
                              if not entry.is_dir() and entry.filename.lower().endswith('.gb')
                              and '__MACOSX' not in entry.filename.replace('\\', '/').split('/')
                              and not entry.filename.replace('\\', '/').rsplit('/', 1)[-1].startswith('._')]
                if len(candidates) != 1:
                    raise ConversionError('Choose a ZIP containing exactly one .gb cartridge. Other files are ignored.')
                entry = candidates[0]
                if entry.flag_bits & 1:
                    raise ConversionError('Password-protected ZIP cartridges are not supported.')
                if stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG):
                    raise ConversionError('The ZIP cartridge must be a regular file.')
                with archive.open(entry) as cartridge:
                    header = cartridge.read(0x150)
                    validate_header(header, entry.file_size)
                    data = header + cartridge.read()
                return data, display_name(entry.filename)
        except (zipfile.BadZipFile, EOFError, RuntimeError, NotImplementedError, zlib.error, lzma.LZMAError) as error:
            raise ConversionError('The ZIP is damaged, encrypted, or uses an unsupported compression method.') from error
    source.seek(0)
    if format == 'gb':
        validate_header(source.read(0x150), length)
    elif format == 'raw':
        if not 1 <= length <= MAX_RAW:
            raise ConversionError('Raw programs must contain 1–4096 bytes, loaded at address 0100.')
    else:
        raise ConversionError('Choose Game Boy ROM or raw test program.')
    source.seek(0)
    return source.read(), display_name(name)


def load_rom(data, format):
    if format == 'raw':
        if not 1 <= len(data) <= MAX_RAW:
            raise ConversionError('Raw programs must contain 1–4096 bytes, loaded at address 0100.')
        rom = ROM(data, 0x100)
    elif format == 'gb':
        validate_header(data[:0x150], len(data))
        # MBC1M uses different address wiring. Conservatively reject its usual
        # repeated-header signature rather than silently using ordinary MBC1.
        if data[0x147] in (1, 2, 3) and len(data) == 1048576:
            logo = data[0x104:0x134]
            if any(logo) and logo == data[0x40104:0x40134]:
                raise ConversionError('This appears to be an MBC1M multicart; its alternate address wiring is not implemented yet.')
        rom = ROM(data, 0, mbc1=data[0x147] in (1, 2, 3), ram_size={2:8192,3:32768}.get(data[0x149],0))
    else:
        raise ConversionError('Choose Game Boy ROM or raw test program.')
    return rom


def display_name(name):
    name = str(name).replace('\\', '/').rsplit('/', 1)[-1]
    return ''.join(c for c in name if c.isprintable())[:80] or 'Imported cartridge'


def convert(data, name='Imported cartridge', format='gb', mode='portable', online=False, display='registers', startup='diagnostic'):
    if mode not in MODES:
        raise ConversionError('Choose a supported execution mode.')
    if display not in ('registers','background'):
        raise ConversionError('Choose registers or the background memory view.')
    if startup not in STARTUPS:
        raise ConversionError('Choose a supported startup profile.')
    if startup == 'dmg' and format != 'gb':
        raise ConversionError('The DMG startup profile requires a Game Boy cartridge.')
    data, name = read_source(data, name, format)
    rom = load_rom(data, format)
    initial = dmg_registers(data) if startup == 'dmg' else None
    if mode == 'streaming' and rom.paged:
        raise ConversionError('Dense ROMs require Compatible, Automatic or Manual checkpoints. Streaming supports only sparse ROMs (at most 1024 bytes differing from the most common byte).')
    name = display_name(name)
    # Existing builders write generated assets only in this disposable directory.
    # In the service /tmp is tmpfs. Neither input filenames nor ROM instructions
    # ever become filesystem paths or code executed by the converter.
    with tempfile.TemporaryDirectory(prefix='dmgss-convert-') as folder:
        out = Path(folder) / 'page'
        if mode == 'automatic':
            build_automatic(rom, out, cartridge='imported', initial=initial)
        elif mode == 'checkpoint':
            build_checkpoint(rom, out, cartridge='imported', initial=initial)
        else:
            build(rom, out, bounded=mode == 'portable', initial=initial)
        if display == 'background':
            install_background(out)
        document = (out / 'index.html').read_text()
        document = re.sub(r'<link rel="stylesheet" href="([\w.-]+)">',
                          lambda m: '<style>' + (out / m[1]).read_text() + '</style>', document)
    safe_name = html.escape(name)
    document = document.replace('DMGSS · Dot Matrix Styles', f'{safe_name} · DMGSS')
    document = document.replace('SYSTEM DIAGNOSTIC', 'IMPORTED CARTRIDGE')
    document = document.replace('Old hardware.<br> New rules.', 'Your ROM.<br> CSS runtime.')
    document = re.sub(r'<nav class="cartridges".*?</nav>', '<nav class="cartridges imported-name" aria-label="Cartridge">' + safe_name + '</nav>', document)
    document = re.sub(r'<p class="(?:mode-switch|automatic-link|checkpoint-link)">.*?</p>', '', document)
    document = re.sub(r'<aside id="about">.*?</aside>', lambda _: (
        '<aside id="about"><h2>Converted cartridge</h2>'
        f'<p class="conversion-caveat">{CAVEAT}</p><p>{LIMITS}</p><p class="startup-note">{STARTUP_NOTES[startup]}</p>'
        f'<p><strong>{safe_name}</strong><br>{len(data):,} bytes · {html.escape(MODES[mode])}</p>'
        f'<details><summary>ROM fingerprint</summary><code>{hashlib.sha256(data).hexdigest()}</code></details>'
        + ('<p>Reset converts the embedded bytes again on the server. Run and Pause make no server requests. '
           'Use Download HTML in the loader for an offline copy.</p><p><a href="/convert/">Load another ROM</a></p>' if online else
           '<p>This file includes its ROM and styles. Keep it together as one HTML file; no server is needed. Reset reloads this file.</p>')
        + '</aside>'), document, flags=re.S)
    # A user's program writing A5 is not our diagnostic's success signal.
    document = document.replace('<span class="passed">TEST PASSED</span>', '')
    document = document.replace('</head>', '<style>.halt-message .stopped{display:inline-block!important}'
        '.imported-name{display:block;overflow-wrap:anywhere;min-height:30px}'
        'code{overflow-wrap:anywhere;font-size:11px}.conversion-caveat{border-left:2px solid #b1c37e;padding-left:12px}'
        '.import-reset{display:contents}.import-reset button{border:0;background:transparent;cursor:pointer;color:inherit;font:inherit}'
        '</style></head>')
    # Self-contained fallback instructions must not silently switch to built-in ROMs.
    document = re.sub(r'<a class="portable-link" href="[^"]+">.*?</a>', '<span>Convert this ROM in Compatible mode.</span>', document)
    document = document.replace('<a href="/checkpoint/">manual checkpoints</a>', 'manual checkpoints')
    document = document.replace('<a href="/portable/">compatible mode</a>', 'compatible mode')
    document = document.replace('<a href="/portable/">Try compatible mode</a>', 'Convert in Compatible mode')
    document = document.replace('<a href="/portable/">Compatible mode</a>', 'Compatible mode')
    document = document.replace('href="./"', 'href=""')
    document = document.replace('<a class="wordmark" href="">', '<a class="wordmark" href="#about">')
    if online:
        fields = {'payload': base64.urlsafe_b64encode(data).decode(), 'name': name, 'format': format, 'mode': mode, 'display': display, 'startup': startup, 'delivery': 'open'}
        inputs = ''.join(f'<input type="hidden" name="{k}" value="{html.escape(v, quote=True)}">' for k, v in fields.items())
        document = document.replace('<a class="reset" href="">RESET</a>',
            '<form class="import-reset" method="post" action="/convert/">' + inputs + '<button class="reset" type="submit">RESET</button></form>')
        document = document.replace("form-action 'none'", "form-action 'self'")
    return document


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rom', type=Path)
    parser.add_argument('-o', '--output', type=Path, required=True, help='New HTML file (existing files are never overwritten)')
    parser.add_argument('--format', choices=['gb', 'raw'], default='gb')
    parser.add_argument('--mode', choices=MODES, default='portable')
    parser.add_argument('--display', choices=['registers','background'], default='registers')
    parser.add_argument('--startup', choices=STARTUPS, default='diagnostic')
    args = parser.parse_args()
    try:
        if not args.rom.is_file():
            raise ConversionError('Input must be a regular ROM file.')
        with args.rom.open('rb') as source:
            document = convert(source, args.rom.name, args.format, args.mode, display=args.display, startup=args.startup)
        with args.output.open('x', encoding='utf-8') as output:
            output.write(document)
    except (OSError, ConversionError) as error:
        parser.exit(2, f'Conversion failed: {error}\n')
    print(f'Created {args.output}. {CAVEAT}')


if __name__ == '__main__':
    main()
