# Implementation milestones

1. **Shipped:** repository hygiene, reproducible build/test tooling.
2. **Shipped:** responsive console shell, standalone CSS clock and state storage.
3. **Shipped (subset):** embedded original diagnostic ROM: instruction fetch/decode, registers,
   arithmetic/flags, branches, writable memory and visible results.
   **Addressing milestone:** 127 opcodes, BC/DE/HL/SP word operations, indirect
   byte loads/stores, HL post-increment/decrement, and readable embedded ROM data.
   Tile lab now runs a pointer-based copy loop.
   **Stack milestone:** 152 opcodes, PUSH/POP, CALL/RET (including conditions),
   conditional JP, signed SP arithmetic and two-byte SP stores. Stack lab runs
   nested subroutines.
   **ALU milestone:** 228 base opcodes, complete 8-bit ALU, accumulator rotates,
   DAA and flag controls.
   **CB milestone:** all 256 prefixed operations, atomic two-byte retirement,
   BIT read-only access and RAM/VRAM modification. Independent coverage now
   includes 14,848 upstream cases.
   **High RAM milestone:** all restart vectors and LDH forms, all 127 HRAM
   bytes, executable mapped RAM, and atomic instruction-fetch validation.
   Coverage now includes 15,232 independent cases.
   **Interrupt milestone:** DI, delayed EI, RETI, IE/IF register semantics,
   priority dispatch and the HALT bug. 15,328 independent instruction cases.
   **Cycle milestone:** instruction-duration accounting, conditional timing,
   CB memory timing and 20-T-cycle interrupt entry, retained across all modes.
   258 additional independent timing cases; existing SM83 cases now score durations.
   **Timer milestone:** DIV/TIMA/TMA/TAC, all four rates, DMG falling-edge
   effects, delayed reload and timer-driven HALT wakeup. Eleven reduced Mooneye
   timer bodies retain their hardware-verified assertions.
   **Serial milestone:** disconnected SB/SC transfers, 512-T-cycle bit periods,
   completion interrupts and HALT wakeup, with a bounded text/hex output monitor.
   Internal transfers continue across banks; external transfers wait for a clock.
   **Dense ROM milestone:** full-density 32 KiB ROM-only cartridges and 4 KiB raw
   programs use paged CSS lookup in Compatible, Automatic and Manual modes,
   including cross-page fetches and retained execution. Streaming keeps its sparse limit.
   **Work RAM milestone:** 256 physical bytes at C000–C0FF with their E000–E0FF
   echo aliases, including execution, stack/interrupt access and retained copies.
   **Compact automatic storage:** adjacent physical RAM bytes share exact 16-bit
   scroll cells. The same memory map now needs 499 cells instead of 897; CPU
   byte semantics and manual checkpoints are unchanged.
   **Full work RAM:** 8 KiB at C000–DFFF, with E000–FDFF echo aliases,
   word-packed CPU state, grouped automatic readers and complete manual banks.
   **MBC1 ROM banking:** 32 KiB–2 MiB type-01 cartridges without external RAM,
   bank-zero translation, address-line masking and retained bank selection.
   Cartridge RAM: types 02/03 retain 8/32 KiB, including enable and bank selection;
   saves are session-only. Next: persistent saves, full bus timing and STOP. See [external-test status](COMPATIBILITY.md).
4. **Started:** full 8 KiB writable VRAM and verified two-bitplane tile viewer.
   **LCD timing foundation:** LCDC/STAT/LY/LYC, fixed-duration scanlines,
   VBlank/STAT interrupt requests and LCD-driven HALT waits across banks.
   **Background palettes:** BGP read/write and live tile shade mapping, including
   palette changes retained across continuation modes.
   **Background memory view:** 160×144 pixels, both tile maps, signed/unsigned
   tile addressing, SCX/SCY wrap, BGP and LCD/BG blanking. Available in every
   mode and as an optional converted-ROM display. Automatic/Streaming pause
   to inspect; continuous background updates need further memory optimization.
   Still needed: scanline pixel capture, window line timing, variable mode-3 timing
   and DMG startup/STAT quirks.
5. Complete SM83 control/timing behavior, hardware interrupt sources, timers and DMA, verified against test ROMs.
6. **Joypad foundation:** FF00 matrix selection, falling-edge interrupts and native toggle controls in continuation modes. Input is retained at batch boundaries; manual copying stays explicit. Live graphics, further cartridge banking and game testing remain.

Audible output and persistent saves require separate feasibility research. HTML file
inputs cannot expose ROM bytes to CSS: local import needs a JS loader or an
external conversion step. **Shipped:** offline Python conversion plus a native
HTML upload/download form. Both generate a self-contained HTML/CSS page for
small test programs, unbanked 32 KiB ROMs or MBC1 up to 2 MiB with supported RAM wiring,
regardless of byte density.
The converter never executes the program; importing does not imply game
compatibility. See [the converter](CONVERTER.md). No full-speed promise.


Browser portability: **shipped bounded compatible mode**, with 128 generic CSS
instruction stages, both original cartridges and reset. Verified on Chromium and
Linux WebKit, including an older build without CSS `if()`. The user confirmed
Compatible mode on iOS Chrome. Streaming mode retains its explicit
startup diagnostics. See [the architecture](ARCHITECTURE.md#bounded-compatible-mode-build-04).


**Shipped experimental manual checkpoints:** two reusable native input banks
continue in 128-instruction batches, with user taps to save changed bits and
commit each batch. Tests cover continuation beyond 1,000 instructions. This mode
remains available for browsers without the scroll timelines used below.

**Shipped experimental automatic continuation:** two scroll-offset banks retain
CPU state across reusable 128-instruction batches, with no further input after
Run. Chromium and current Linux WebKit tests cover ongoing execution, pause,
reset, branches, retained registers/VRAM, HALT, traps and bookkeeping wraparound.
The user confirmed the automatic counter keeps advancing in their iOS Chrome
setup. Other features, pause/resume and broader device coverage remain unverified
on actual iOS. Practical game speed remains open; this is not a complete
Game Boy emulator. See [automatic storage](ARCHITECTURE.md#automatic-scroll-storage-build-06).

## Commercial-game target

The target is a commercial DMG game running from a `.gb` or ZIP upload, with
working display and controls in the HTML/CSS runtime. Acceptance needs actual
native-input gameplay, not merely successful conversion or a CPU diagnostic.
Use a user-provided cartridge for the final check; do not commit commercial ROMs.

- ZIP/GB intake: streaming uploads without a fixed byte cap; exactly one selected
  `.gb` member, request-local cleanup, native reset and offline downloads.
- Remove unsupported cartridge-bank ceilings through implemented mapper behavior
  and scalable ROM lookup, not by silently accepting inaccessible data.
- DMG startup register profile: optional CPU/implemented-I/O initialization,
  retained through all modes and reset; RAM/VRAM and internal phases remain
  explicit approximations.
- Joypad: native toggle controls, retained batch input, FF00 selection and falling-edge
  interrupt requests including HALT wakeup. OAM and OBJ palettes now retain state; FEA0–FEFF uses the unblocked DMG unused-bus behavior. OAM DMA now retains timed transfers; remaining work includes general DMA bus conflicts and remaining I/O.
- Reduce RAM propagation work by inheriting unchanged pages through CPU stages;
  retain full memory semantics and both browser decoders.
- Automatic/Streaming HALT advances to the next peripheral event rather than
  spending a generic CPU stage on every four idle clocks. Timer reloads, DMA,
  newly sampled controls and pending interrupts retain their existing ordering.
  With all STAT sources disabled, LCD waits stop at VBlank instead of every
  intermediate mode/line edge; any enabled STAT source preserves those edges.
  This reduces idle work; it does not accelerate busy ROM loops or supply a
  continuous game display. Compatible/Manual stepping remains unchanged.
- Window and sprite composition are implemented in the paused memory view; add a continuously useful display, then address CPU/display
  throughput. The current paused memory view and slow full-bank copies are not
  a playable-game result.
- Run independent hardware tests plus the selected game's boot, menus and input.
  Record remaining timing/audio/save limitations explicitly.

Current cartridge-RAM validation uses full nonzero 8/32 KiB fixtures, including
rewrites to zero and post-HALT retention. The 32 KiB Automatic fixture passes
Chromium and Linux WebKit after splitting readiness expressions and shortening
the CPU pipeline. WebKit peaked at 8.14 GiB under a 10 GiB container limit; the
same case exceeds 6 GiB. These costs remain a practical compatibility problem.

The official freely distributed **Tobu Tobu Girl** cartridge has been accepted
through normal ZIP upload with the optional DMG startup profile. The window
candidate completed the work-RAM, OAM and HRAM clear and the WY/WX writes,
then trapped after 25,972 instructions at PC 01BA: `LDH [26],A`, an NR52
sound-power write. The next observed blocker is APU control behavior. This
fresh run used no browser scripts or runtime network requests. The preceding
unused-bus run reached a 9.72 GiB container peak under a 10 GiB limit without
OOM; this is not a practical mobile-memory claim. No complete boot, title
screen or gameplay is verified. A user-supplied game still needs its own check.


## APU control milestone (0.35 candidate)

FF10–FF3F now maps the sound control registers, unused register holes and inactive
wave RAM. CPU reads apply hardware masks. NR52 status derives from DACs, triggers,
length expiration and channel-1 sweep, including trigger/second overflow and
clearing a previously used negate bit. Power-off retains DMG length counters and
wave RAM while clearing control registers. DIV falling edges clock the frame
sequencer, including while HALTed. Word writes apply their two bytes in order.

This adds no audible output: waveform generators, envelope output and mixing
remain ahead. Active wave-RAM data and instruction fetches explicitly trap until
we can implement their access windows/corruption. Frame/register races use the
existing instruction-boundary timing approximation. The startup profile includes
the final boot-chime latches with an explicit phase-zero approximation.

The previously recorded fresh Tobu upload stopped at NR52 before this change.
A fresh APU-enabled normal ZIP upload passed NR52 and reached 44,160 instructions
without a fault in a 45-minute observation. Native pause settled at 45,312
instructions (PC 0934), with all 12,691 retained fields captured from CSS. It
made no runtime requests and contained no scripts. This still does not verify a
completed boot, title screen or gameplay. A debug continuation from that captured
state is separate from fresh-upload acceptance.


## OAM DMA milestone (0.36 candidate)

FF46 schedules a 160-byte transfer from the currently mapped ROM, VRAM,
cartridge RAM or WRAM. One M-cycle passes before copying begins; a restart lets
the previous transfer run during that delay. DMG source pages E0–FF mirror
C0–DF. Progress and source selection survive continuation banks and HALT idle
clocks; pause and faults freeze them. OAM reads return FF and writes are ignored
while the DMA bus is occupied.

The CPU may use HRAM and FF46 during DMA. Other conflicts trap pending actual
bus-arbitration behavior; this is not a complete DMA bus scheduler. CPU writes
still take effect at the instruction boundary, including word transfers.
LCD-mode VRAM/OAM restrictions, corruption and live scanline output remain unimplemented.
Original component tests use the timing and mapping documented by Mooneye;
passing them is not a whole Mooneye ROM or game compatibility claim.

## Automatic storage propagation (0.37 candidate)

Automatic and Streaming storage can capture bounded marker-target expressions
at the CPU output, then clear inherited work/video/cartridge RAM aliases before
the scroll-cell descendants. Source-bank immutability, activation and complete
readiness remain unchanged. Never-used cells have constant zero targets; both
banks share their marker rule to preserve generated-document size budgets.

The layout uses the existing native-CSS-conditional capability gate. Browsers
without that capability retain the original marker calculations. Applying the
scoped layout unconditionally raised the Linux WebKit RAM-fill peak from about
3.0 GiB to 5.6 GiB, despite passing retention tests. Forced-fallback Chromium
coverage checks every work-RAM byte as well as the selected storage path.

Full 8/32 KiB cartridge-RAM retention passed in Chromium and Linux WebKit. The
Chromium cases took 1.7/5.2 minutes, compared with 1.6/5.2 minutes on the unchanged
DMA commit. The WebKit sequence approached its 10 GiB container cap without an
OOM kill; the earlier isolated 8.14 GiB measurement is not a current upper bound.

The preceding APU debug continuation was killed at the 10 GiB container limit;
its last recorded state was 55,040 instructions without a CPU fault. Two storage
experiments reached a paused 61,568-instruction checkpoint with identical values
for all 12,695 retained fields and no runtime scripts or requests. These resumed
actual CSS state from instruction 45,312; they are not fresh-upload boot tests.
Running memory remained about 7.5 GiB, so this is still far from mobile-ready.
Gated-layout retention passed in both engines, including the forced fallback
and desktop checks. A continuation from the complete 60,672-instruction CSS
checkpoint has crossed the 16-bit counter wrap without a fault; observation is
still in progress. No title screen, gameplay or useful execution speed is
established.


## Object composition (0.38.1 candidate)

The paused memory view combines background, window and up to 40 OAM entries.
It supports 8×8/8×16 objects, unsigned tile selection, flips, both OBJ palettes,
color-zero transparency, the first ten Y-eligible entries per row, X/OAM drawing
priority and background priority after selecting the winning object pixel.

The renderer uses CSS gradients and masks over retained memory. Python builds
only generic selectors and original test inputs. An independent pixel oracle
uses the [Pan Docs OAM rules](https://github.com/gbdev/pandocs/blob/master/src/OAM.md).
This does not implement scanline capture, changing OAM during a scanline, live
animation, mode-3 stalls or hardware-test-ROM completion. Game boot, gameplay,
throughput and practical mobile memory still require verification.

The renderer passed 43 independent raw-memory pixel cases, fractional sizing,
and CPU-authored GB/ZIP uploads with JavaScript disabled. Chromium covered all
four execution modes and desktop/mobile layouts; Linux WebKit covered Automatic,
Compatible and Manual. Existing background/window pixel tests also passed.

Memory remains a significant limitation. A full Automatic page with 40 objects
and nonzero VRAM exhausted a 6 GiB WebKit container; the same seed without objects
passed just below that limit. The object page passed alone under 10 GiB, but
opening a subsequent test context in that browser exhausted even that budget.
Capacity tests therefore use a separate browser worker. The complete supported
WebKit sequence then passed with a 9.18 GiB container peak and no OOM event;
this does not fix heavy page transitions in the application. The smaller
upload/reset cases passed in 6 GiB. These are container measurements, not iOS
certification or evidence of practical mobile gameplay.

The [reader experiments](READER_EXPERIMENTS.md) record rejected attempts to
reduce Automatic style work. Complete-state Chromium gains did not survive
WebKit input and page-transition memory checks; the combined readers remain.

## Smaller display color calculations

Background and object gradients now share exact integer color selection with
fewer arithmetic gates. The renderer stylesheet shrank by 55,200 bytes. Existing
independent background/window/object pixel checks, fractional sizes, native
GB/ZIP sprite upload/reset and offline background downloads pass in Chromium
and Linux WebKit. The full Automatic forty-object retention case also passed
under its existing 10 GiB cap (8.95 GiB peak, no OOM event).

In a static forty-object scene, four measured loads per variant after warmup
produced identical screenshots. Median Chromium task time fell from 1.821 to
1.313 seconds. This is a renderer microbenchmark, not CPU/game throughput or a
fix for live graphics, heavy page transitions, or practical mobile memory use.

## Longer idle waits with APU control

Automatic and Streaming can count up to four APU frame edges in one sleeping
step, stopping at the first frequency-sweep clock. Length counters and status
retain the result of each intervening clock. Timer, serial, DMA, input and LCD
interrupt boundaries still take precedence. The maximum idle interval grows
from 8,192 to 32,768 T-cycles; normal CPU instructions are unchanged. This
reduces idle stages within the existing timing model, not CPU instruction work,
and adds neither audible output nor verified gameplay performance.

A synthetic 64-VBlank wait loop produced identical final values for all 12,695
fields in four baseline/candidate Chromium runs in ABBA order. Median browser
task time was 58.31 seconds before and 36.04 seconds after (38.2% lower).
Each run used a fresh browser. This small HALT-heavy benchmark does not establish
commercial-game throughput or reduce the full-memory cost of browser pages.
