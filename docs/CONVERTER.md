# ROM conversion

[Open the loader](https://dmgss.zachd.duckdns.org/convert/) using the existing
homelab login. Select a .gb cartridge or ZIP, its layout, execution mode and display, then choose
**Convert & run** or **Download HTML**. The original sample ROM linked in the
loader exercises nested subroutines; after Run it halts at 53 instructions,
with A=165 and SP=49216. It includes no Nintendo logo or boot ROM and is an
original CPU fixture, not a claim of physical cartridge compatibility.

The loader also offers an original **work RAM sample**. It checks both directions
of C000–DFFF and its E000–FDFF echo aliases and halts after **24 instructions with A=165**.
An original **MBC1 sample** calls bank 2, then reads bank 1 through zero-bank
translation. It halts after **13 instructions with A=17 and RAM C000=42**.

## The caveat

Conversion uses Python outside the browser. It encodes ROM bytes as CSS data and
generates generic CPU stages. It never executes the ROM or precomputes a trace.
The generated page executes in HTML/CSS, with scripts and WebAssembly forbidden.
The complete application therefore includes an external conversion step; the
emulator's browser runtime remains HTML/CSS-only.

The browser form uploads your file to the server. Inputs and generated pages
are not retained: processing is request-local, with temporary generated assets
on tmpfs and cleanup after generation. No ROM bytes or filenames are put in
URLs or request logs. The generated HTML contains the encoded ROM; keep that in
mind when sharing it. Use offline conversion if the ROM should never be uploaded.

## Offline command

Python 3.11+ is sufficient; the converter itself has no third-party dependencies:

```sh
python3 tools/convert.py demo.gb --display background -o demo.html
python3 tools/convert.py demo.zip --mode automatic -o demo.html
python3 tools/convert.py demo.bin --format raw --mode automatic -o demo.html
```

The output path must be new; existing files are never overwritten. Open the
single HTML file in a supported browser. No server, extra assets or network
requests are needed for execution. Its Reset link reloads the file. A mobile OS
may open downloaded HTML in a previewer instead of a full browser; use the
server's Convert & run option in that situation.

Modes: `portable` (default, up to 128 instructions), `automatic` (scroll-timeline
continuation), `checkpoint` (user-clocked bit saves), and `streaming` (one instruction per scroll commit). The generated file contains the selected mode only. Convert again to
choose another mode; fallback messages do not switch to an unrelated cartridge.

Display: `registers` (default) or `background` (`--display background`). The
background view decodes committed VRAM into 160×144 pixels using LCDC, SCX/SCY
and BGP. It includes both maps and signed/unsigned tile addressing. It does not
record scanlines. The WY/WX window and OAM sprites are composed from committed memory. Reset preserves the selected display. In Automatic and Streaming modes, pause
to inspect the background; CPU progress remains visible while running.

## Startup state

The loader and CLI offer `diagnostic` (default) and `dmg` startup profiles:

```sh
python3 tools/convert.py game.zip --mode automatic --startup dmg --display background -o game.html
```

Diagnostic reset preserves the original zeroed-CPU test environment. The DMG
profile starts A=01, BC=0013, DE=00D8, HL=014D, SP=FFFE and PC=0100. F is 80
for a zero header checksum byte, B0 otherwise. It initializes implemented I/O
including DIV=AB, IF=E1, LCDC=91, STAT=85, LY=00 and BGP=FC. These register values
follow [Pan Docs](https://gbdev.io/pandocs/Power_Up_Sequence.html#console-state-after-boot-rom-hand-off).
The DMG profile requires a `.gb` cartridge, either directly or inside a ZIP.

This is a register profile, not execution of a boot ROM. RAM/VRAM are zeroed,
including where boot logo tiles would reside. Unimplemented hardware remains
unimplemented. Divider low phase is fixed at zero; LCD timing begins on internal
line153/dot4, which gives LY=0/mode1. Those phases are deterministic approximations,
not a claim to reproduce the boot sequence's exact timing. Reset and downloaded
HTML preserve the selected profile. LCD-enabled HALT continues peripheral clocks;
pause Automatic/Streaming to inspect a stable background.

## Current limits

- `gb`: ROM ONLY (type 00) at 32 KiB, or MBC1 (type 01) at 32, 64 or
  128 KiB. ROM header size 00/01/02 must match the exact file length; RAM size
  must be 00. Larger ROMs, RAM/battery types and other controllers are rejected. CGB-only ROMs
  are rejected. Logo and header checksums are not a boot/compatibility test and
  are not enforced. See [Pan Docs](https://gbdev.io/pandocs/The_Cartridge_Header.html).
- `raw`: 1–4,096 bytes, loaded at 0100. No header is interpreted.
- Compatible, Automatic and Manual modes accept every byte density: all bytes
  in a valid-size file are encoded.
  Dense ROMs use paged CSS lookup; sparse files keep the smaller direct lookup.
  Generated HTML can be several MiB. Prefer Compatible or Automatic mode;
  Manual bit copying can be very slow with many distinct pages. Streaming
  accepts at most 1,024 bytes differing from the most common byte; larger
  lookup graphs failed in its former animation banks. The replacement scroll
  storage keeps this conservative cap pending separate dense-streaming validation.
  Worst-case 32 KiB files are checked against HTML budgets of 16 MiB (Compatible),
  32 MiB (Automatic) and 144 MiB (Manual). Full work and video RAM make even small programs
  large documents; manual pages can be slow on memory-constrained devices.
  The 128 KiB MBC1 budgets are 40, 52 and 160 MiB respectively.
- Uploads have no fixed byte cap. File parts stream to temporary memory-backed files.
  ZIPs must contain exactly one regular `.gb` member (case-insensitive); folders
  and unrelated files are ignored, including macOS resource-fork metadata.
  Archive paths are never extracted. Encrypted, damaged or ambiguous archives
  are rejected. Reset and downloaded HTML contain the selected cartridge only.
  Physical server storage, processing time and browser memory remain finite;
  removing an upload cap does not implement larger cartridge hardware.
- With the default diagnostic reset, PC starts at 0100; CPU registers including SP start at zero. IF reads E0, SC reads 7E and
  TAC reads F8 initially because their unused bits read as one; IE and IME are zero. No boot ROM or
  post-boot state is synthesized. The CPU still supports 243 unprefixed and 256 CB-prefixed instructions, 8 KiB
  of work RAM, 127 bytes of high RAM, 160 bytes of OAM and 8 KiB of VRAM (optional background memory view). DI/EI/RETI, software interrupt requests and the HALT bug are supported.
  The Machine inspector counts T-cycles modulo 65,536; bus timing is approximate and HALT idle
  clocks are excluded from that CPU-work counter. DIV/TIMA/TMA/TAC and timer
  interrupts, including HALT wakeup, are supported at M-cycle boundaries.
  Disconnected SB/SC transfers and a 16-byte serial output monitor are supported;
  a full byte needs multiple batches. Clock phase and bus-write timing remain approximate.
  Diagnostic reset starts LCDC off and STAT at 84; the DMG profile uses the values above. LCDC/STAT/LY/LYC, VBlank and STAT requests
  use fixed-duration scanlines, including HALT waits. Scanline pixel capture, window line timing, LCD
  startup quirks, STAT write glitches and VRAM/OAM bus restrictions are absent.
  Larger cartridge banking, persistent cartridge saves, full graphics, cable peers and audible output are unimplemented. APU register/control behavior is supported; active wave-RAM accesses still trap. Unknown instructions and unmapped
  accesses trap. HALTED means the program halted, not that a game is compatible.

ZIP handling is also available offline and needs only the Python standard library.
The server additionally uses Werkzeug to stream multipart file uploads.

The online result is also self-contained for execution. Reset resubmits its
embedded bytes for fresh conversion; Load another ROM returns to the picker.
Download HTML omits that server dependency. No per-instruction server calls,
server-side emulation, persisted sessions or JavaScript loader are involved.

## Run the service locally

```sh
python3 -m pip install -r requirements.txt
python3 tools/build.py
python3 -m gunicorn --chdir tools --bind 127.0.0.1:8080 --workers 2 --no-control-socket server:application
```

Open `/convert/`. For normal static-only preview, `python3 -m http.server` still
works for built-in cartridges, but it cannot handle conversion POSTs.

The loader also offers an original **dense ROM sample**, containing a full 32 KiB
of varied data and a short diagnostic that checks scattered reads. On success
Machine inspector shows 31 instructions and A=165 (decimal); the program also
writes 165 to RAM C002. Imported
pages deliberately show HALTED rather than TEST PASSED. This is a lookup test,
not a whole-ROM compatibility suite or a game.

MBC1 starts with its five-bit ROM register at zero (effective bank 1). Writes
to 2000–3FFF change that register. Zero translation happens before masking to
the connected ROM address lines, so nonzero selections can map physical bank 0.
Other MBC1 control writes are accepted but have no observable effect for these
small cartridges without RAM. A000–BFFF remains an explicit unsupported-access
trap; open-bus behavior is not modeled. Each fetch/data lane uses the old bank,
and the next instruction sees a successful bank write. See [MBC1](https://gbdev.io/pandocs/MBC1.html).


BGP (FF47) is now available to imported ROMs, with an initial value of zero.
The tile viewer applies its background shade mappings. The optional background view renders 160×144 pixels from committed memory;
it does not establish game compatibility. Conversion still only encodes ROM data.

## Joypad controls

Automatic, Streaming and Manual checkpoints expose eight native checkbox
controls. Tap a control to hold its button, and tap again to release it; Tab and
Space provide keyboard access. Controls are toggles because short physical
presses could be missed by these slow batches. They do not use JavaScript.

The requested buttons enter retained state at the next completed batch. They
cannot change the instructions already evaluated in the current batch. Manual
users must save the changed input bits along with CPU/RAM state before committing.
Pausing freezes emulated input; button changes are applied after resuming.
Compatible mode reads and writes JOYP with released inputs and has no live
controls. Reset clears the toggle controls along with the machine.

JOYP implements both selection groups and press-edge interrupts, including HALT
wakeup. This is batch-sampled input, not physical switch timing, bounce, SGB
signaling or STOP support. Input support alone does not establish gameplay.

OAM at FE00–FE9F and OBP0/OBP1 at FF48–FF49 now round-trip through CPU accesses
and retained banks. They are initialized to zero for deterministic startup.
OAM DMA retains partial transfers. The memory view composes sprites, including flips, palettes, the ten-per-line limit and DMG overlap/background priorities. LCD-mode access restrictions and scanline output remain absent.
The view can require substantial additional browser memory: a full 40-object
Automatic fixture exceeded 6 GiB in Linux WebKit, and heavy-page transitions
exceeded 10 GiB. Smaller upload/reset fixtures passed under 6 GiB. See the
[measured limitations](ROADMAP.md#object-composition-0381-candidate); mobile
gameplay is not established.
