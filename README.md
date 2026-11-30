# DMGSS

A Game Boy emulator experiment written in **HTML and CSS**, with no runtime
JavaScript or WebAssembly. Python generates repetitive CSS at build time;
browser automation is used only for testing.

## Status

Early development. Not yet a general-purpose Game Boy emulator.
The current build executes original embedded ROMs on a CSS CPU supporting 243 unprefixed and all 256 CB-prefixed instructions with
16-bit register pairs, indirect addressing, stack/subroutines, the complete 8-bit ALU, decimal adjustment, arithmetic flags, branches and 8 KiB of work RAM with the E000–FDFF echo mirror, plus 127 bytes of high RAM and 160 bytes of object attribute memory.
Power on to run it; the screen reports success or a CPU trap. Tile lab runs a
second original ROM that sets BGP and copies a four-shade tile from ROM data into 16 bytes of VRAM using pointers. Stack lab exercises nested calls and saved registers. The full
PPU and game compatibility remain ahead.
[Try Joypad lab](https://dmgss.zachd.duckdns.org/automatic/joypad/): native toggle buttons wake an original ROM through JOYP interrupts. Tap to hold, tap again to release; inputs are sampled at continuation boundaries. Compatible mode has no live controls.
[Try LCD timing](https://dmgss.zachd.duckdns.org/automatic/lcd/): a ROM waits for scanline 2 and wakes through a STAT interrupt. LCDC/STAT/LY/LYC and VBlank requests use fixed-duration scanlines; scanline pixel capture remains ahead.
[Try VRAM lab](https://dmgss.zachd.duckdns.org/automatic/video/): copy a tile from the last VRAM page across a checkpoint. All 8 KiB are retained.

[Try Palette lab](https://dmgss.zachd.duckdns.org/automatic/palette/): ROM code reverses the tile’s shades through BGP without changing its VRAM bytes. This remains a tile viewer, not LCD frame rendering.
[Try Background](https://dmgss.zachd.duckdns.org/automatic/background/): a ROM draws and scrolls a 160×144 background from VRAM; pause to inspect it. Both tile maps, signed tile data, BGP and the WY/WX window overlay are supported. The view also composes 8×8/8×16 sprites from OAM with DMG priorities. It shows committed memory; scanline capture and continuous display remain ahead. The converter offers this view with `--display background`.
MBC1 cartridges can retain 8/32 KiB of cartridge RAM. Battery saves are session-only: reset or closing the page loses them. Large RAM configurations need substantial desktop memory: measured 32 KiB cases include Chromium Manual above 6 GiB and the current Linux WebKit Automatic sequence near 10 GiB. Mobile cartridge compatibility is unverified.
OAM DMA copies mapped ROM/RAM into sprite memory across continuation banks. General DMA bus conflicts and LCD-mode access restrictions remain ahead.
APU control models sound-power registers, channel status, length and sweep; audible output and active wave-RAM timing remain unimplemented.
See [the roadmap](docs/ROADMAP.md) for supported behavior and remaining work.

## Development

- Python 3.11+ and Node.js 22+ for build/test tooling.
- `python3 tools/build.py` generates the static site in `dist/`.
- `python3 -m http.server 8080 --directory dist` serves it locally.
- `python3 -m pip install -r requirements.txt` installs the local converter server.
- `npm ci && npx playwright install chromium webkit` installs browser test tooling.
- `npm test` runs browser tests with page JavaScript disabled.

Four execution modes share the same CPU:

- **Automatic continuation** (`/automatic/`): compact paired RAM storage; press Run once to keep executing
  through reusable CSS scroll-storage banks. Pause retains state; Reset clears it.
  Tested in Chromium and current Linux WebKit. Requires scroll timelines;
  the user confirmed its counter keeps advancing in iOS Chrome. Other features
  still need device checks. Counter, CPU check and Tile lab are included.
- **Compatible mode** (`/portable/`): runs up to 128 instructions in CSS, with
  reset and tile rendering. Tested in Chromium and Linux WebKit (including a
  build without CSS `if()`). The user also confirmed it works in iOS Chrome.
- **Manual checkpoints** (`/checkpoint/`): reusable HTML bit banks allow further
  128-instruction batches. Tap Save next bit for each changed bit, then Run next
  128. This is user-clocked copying, not automatic execution; iOS verification
  of this new mode is pending. State lasts until reset/navigation.
- **Streaming mode** (`/`): one instruction per scroll-storage commit, using
  native CSS conditionals. Requires both CSS `if()` and scroll timelines;
  unsupported syntax and stalled startup are reported in the display.

None of these modes is game-ready. No commercial ROMs or Nintendo boot ROM are bundled.

## Workflow

Each milestone or fix gets a branch, pull request, checks and squash merge.
The public GitHub repository is `zdiemer/DMGSS`. Deployment uses the sibling
`selfhosted` repository's registry, Helm and Traefik conventions.

## Try the homelab build

[DMGSS](https://dmgss.zachd.duckdns.org) uses your existing Authelia login.
See [deployment instructions](docs/DEPLOYMENT.md). Power on to run the built-in
CPU diagnostic, or select Tile lab to watch VRAM fill. On iOS, try
[Compatible mode](https://dmgss.zachd.duckdns.org/portable/) and press Run;
it displays the final state immediately. The A/B/directional controls are not wired yet.

[Try automatic continuation](https://dmgss.zachd.duckdns.org/automatic/): press Run
once to keep incrementing RAM C000 beyond 128 instructions, without saving bits
or committing batches yourself. Pause keeps the last committed state. This new
mode needs a browser with working scroll timelines; use Compatible mode or
manual checkpoints if it reports a browser limit or stalled engine.

[Try manual checkpoints](https://dmgss.zachd.duckdns.org/checkpoint/): the counter
cartridge increments RAM C000 and continues beyond the first 128 instructions.
It usually takes several save taps per batch; programs changing lots of memory
can require hundreds. Keyboard: Tab to the focus link, Enter, then Space to save.

[Try Stack lab](https://dmgss.zachd.duckdns.org/automatic/stack/): nested subroutines
save and restore BC while computing a result, then report TEST PASSED.

[Load a ROM or ZIP](https://dmgss.zachd.duckdns.org/convert/) through a native HTML form,
or convert offline:

```sh
python3 tools/convert.py demo.gb -o demo.html
python3 tools/convert.py demo.zip -o demo.html
python3 tools/convert.py game.gb --mode automatic --startup dmg --display background -o game.html
python3 tools/convert.py demo.bin --format raw --mode automatic -o demo.html
```

**The caveat:** Python performs conversion outside the browser. It encodes ROM
bytes, never an execution trace. The resulting single HTML file runs the CPU in
HTML/CSS with no runtime scripts. Server uploads are not retained; use the offline
command to keep conversion local. Import does not imply game compatibility.
Compatible, Automatic and Manual modes support dense 32 KiB ROM ONLY files,
32 KiB–2 MiB MBC1 cartridges without external RAM, and full 4 KiB raw programs. Streaming retains its sparse-data limit.
The optional DMG startup profile initializes documented CPU and supported I/O
registers without executing a boot ROM; diagnostic reset remains the default.
Uploads have no fixed byte cap. ZIPs select one `.gb` cartridge; supported
cartridge hardware and available memory still constrain execution.
The loader includes original dense-ROM and MBC1 bank-switching samples.
See [converter limits and usage](docs/CONVERTER.md).

[Try ALU lab](https://dmgss.zachd.duckdns.org/automatic/alu/): decimal arithmetic,
carry, bitwise operations and rotations. The CPU is checked against 15,328
independent cases from Mooneye and SingleStepTests. These are adapted CPU-state
checks, not whole-ROM passes; see [compatibility evidence](docs/COMPATIBILITY.md).

[Try Bit lab](https://dmgss.zachd.duckdns.org/automatic/bits/): all CB families,
including register operations and RAM/VRAM read-modify-write instructions.

[Try High RAM](https://dmgss.zachd.duckdns.org/automatic/high/): all restart
vectors, high-memory loads, stack returns and a routine written into RAM.

[Try Interrupts](https://dmgss.zachd.duckdns.org/automatic/interrupts/): software
requests exercise all five priority vectors, delayed EI, RETI and the HALT bug.
The Machine inspector now shows T-cycles for instructions and interrupt entry.
This 16-bit CPU-work counter survives batch transfers and wraps at 65,536.

[Try Timers](https://dmgss.zachd.duckdns.org/automatic/timers/): DIV/TIMA/TMA/TAC
produce a timer interrupt that wakes HALT and returns through the handler.
Eleven reduced Mooneye timer programs check rates, DIV effects and reloads.
Timer clocks advance during active HALT waits; full bus timing remains ahead.


[Try Serial](https://dmgss.zachd.duckdns.org/automatic/serial/): an original ROM
sends **OK**, using both HALT wakeup and completion polling. The console's
serial monitor retains the latest 16 completed bytes as text and hex, including
for converted ROMs. This models a disconnected DMG port, not a link-cable peer;
clock phase and bus-write timing remain approximate. Use automatic mode for a
complete run: a serial byte needs more than one compatible-mode batch.
