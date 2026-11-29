# CSS machine

HTML is the fixed structure, CSS is the runtime, Python is code generation.
The generator emits declarations, never a precomputed sequence of machine states.

Streaming uses one generic CPU read/execute stage and two scroll-storage banks.
Each bank stores resolved integers as native scroll offsets. Timeline readers
recover the source state; the inactive bank copies the result. A complete-bank
readiness check commits it before the next instruction can execute. Automatic
mode shares this storage but evaluates 128 generic stages per commit. Neither
mode precomputes the ROM's executed path.

Pause freezes copying and retains committed state. Reset navigates to a fresh
document. Browser rendering controls throughput; this is an experimental
instruction clock, not a hardware-accurate oscillator.

Research: [x86CSS](https://github.com/rebane2001/x86CSS) demonstrates autonomous
CSS CPU state storage and a style-query clock; [Jane Ori's CPU hack](https://dev.to/janeori/expert-css-the-cpu-hack-4ddj)
explores CSS feedback. DMGSS uses its own generator and machine implementation.
[Pan Docs](https://gbdev.io/pandocs/) is the hardware reference.

## SM83 subset (build 02)

The original subset shipped with 84 unprefixed opcodes: NOP; HALT; register-to-register LD (excluding [HL]);
LD r8,d8; INC/DEC r8; ADD/SUB/CP d8; XOR A; JP a16; JR and all four JR
conditions; LD [a16],A and LD A,[a16]. Z/N/H/C are packed in the F register.
The addressing milestone below expands this to 127. Instruction fetch reads embedded bytes at 0100. The initial registers are zero,
not a boot-ROM or post-boot register image. Mapped RAM is C000–DFFF (C000–DDFF also accessible at E000–FDFF), FF80–FFFE (HRAM), and VRAM 8000–9FFF.

Unknown opcodes and unmapped data accesses trap without advancing PC. HALT
stops execution until reset (interrupt wakeup and the halt bug are not implemented).
The diagnostic performs arithmetic, a RAM roundtrip, comparison and a backwards
loop, then writes A5 to C002 on success. The UI derives success from that memory
byte; it does not set it itself. Inspector values are decimal.

Build 02 was instruction-level execution, without a PPU, timer, interrupt
controller, cartridge banking or audio. Later milestones below add stack,
interrupts, timer/serial circuits, LCD timing and limited MBC1 ROM banking. Full bus timing,
Full PPU behavior and audible output remain unimplemented.


## Tile lab (build 03)

A separate embedded ROM writes all 16 bytes of an original 8×8 tile, then HALTs.
Each pixel reads the corresponding low/high bitplane bits directly from VRAM:
`shade = bit(low, 7-x) + 2 * bit(high, 7-x)`. CSS selects one of four LCD shades.
This lab is a magnified tile viewer. The separate Background view provides
a 160×144 paused background/window/object inspector. OAM DMA, LCD registers
and fixed-duration scanline timing are implemented; scanline pixel capture
and continuously useful graphics remain ahead.
Switching cartridges is normal HTML navigation; no runtime ROM parsing is used.


## Browser compatibility and startup checks

Streaming requires native CSS `if()`, scroll timelines and the CSS math used by
the memory readers. Chrome on iOS uses WebKit, not Chromium. A phone-sized
Chromium test verifies layout/touch interaction, not iOS support.

The old animation-bank implementation stalled in Linux WebKit despite parsing
`if()`, and did not retain full work RAM reliably. Version 0.19.0 replaces it
with the same scroll storage used by Automatic mode, committing one instruction
at a time. Syntax gates and a real clock-progress startup check remain: a page
that parses the syntax but cannot advance reports a stalled engine. A real
opcode fault takes precedence. The machine remains HTML/CSS-only.

CI checks CPU transitions on Chromium and compatible/manual/automatic modes on
Linux WebKit, plus streaming capability detection. These are not real-device
iOS certification. The user confirmed earlier Compatible and Automatic builds
in iOS Chrome; the larger full-RAM pages still need device checks.


## Bounded compatible mode (build 04)

`/portable/` and `/portable/tile/` execute at most 128 instructions in a fixed
chain of nested HTML elements. Every stage has a read element that inherits
resolved typed `--next-*` integers from its parent and an execute element that
computes new `--next-*` values. The last read element exposes the final state
to the existing display. Wrappers use `display: contents` to preserve layout.

The same SM83 instruction definitions drive both modes. Compatible mode replaces
`if()` selection with mutually exclusive integer gates:
`equals(x, k) = max(0, 1 - abs(x - k))`. Each transition is selected with numeric
arithmetic; registered integer properties resolve expressions before inheritance.
This avoids both CSS `if()` and animated-variable feedback. Style queries still
select display states, and CSS math decodes actual VRAM into pixel colors.

Python repeats **generic interpreter stages**, independent of the ROM's executed
path. It never runs the program or emits a trace. Fetch, decode, branches, flags,
RAM writes and HALT happen in the browser. The Run checkbox gates execution;
clearing it recomputes the initial state. HALT/fault freeze later stages. An
infinite loop reaches 128 instructions and displays STEP LIMIT without pretending
to HALT. There is no retained state between runs, clock, continuation or arbitrary
ROM upload. This is bounded interpretation, not an unbounded emulator solution.

Regression tests run with page JavaScript disabled: all CPU cases, reset,
keyboard activation, the diagnostic, four-shade VRAM rendering, traps and budget
exhaustion. Playwright WebKit 2388 passes; a manual additional check with WebKit
2083 (Playwright 1.48.2, `CSS.supports(if(...))` false) passes the diagnostic,
tile, infinite-loop budget and reset. These are Linux WebKit tests, not iPhone
certification. The user subsequently confirmed Compatible mode works in their iOS Chrome
setup; the OS/browser versions were not supplied. This is separate from
validation of the new checkpoint mode below.


## Manual checkpoints (build 05)

`/checkpoint/` feeds the same 128-stage arithmetic CPU from one of two reusable
native HTML checkbox banks. Each bank stores 134,242 bits, including CPU registers,
bookkeeping, peripheral state and 16,671 bytes of RAM/VRAM/OAM/HRAM. A commit checkbox selects the source bank.
No DOM nodes are appended: every run uses the same inputs and CPU stages.

Groups of native inputs precede their matching readers. Local sibling selectors
expose checked bits without `:has()`, which produced stale reads in WebKit.
Source readers initialize physical RAM and typed next-register fields. Separate selectors expose
inactive bits directly at the difference stages, so saving a bit does not change
the inherited CPU state. Raw bits are reset within each reader or comparison stage. Small typed helpers
materialize words; retained RAM is carried as plain integer tokens.
The pipeline inherits its starting state from the selected bank. At the output,
CSS compares each result bit to the inactive bank, counts differences, and
shows the label for the first differing bit. The index is split into a group
and slot (32 bits per group) for the display queries: in Chromium, the long
minimum expression exposed index 707 while its direct style equality query
failed to show the control. Group/slot queries fix the reproduced case and
cover high RAM bits in the stack continuation test. A **user action** flips that input;
the other labels are hidden. Storage inputs have `tabindex="-1"`; the visible
keyboard link focuses the required input via its fragment, then Space flips it.
Only the current keyboard link participates in normal tab order. Each save leaves
the source bank immutable, so the program's result does not change during copying.
Only when all bits match does the commit control appear. Toggling it swaps banks
and evaluates the next batch. This permits ongoing manually clocked execution
without raising the stage budget or precomputing a ROM execution trace.

This is not automatic state capture: one tap/key activation is needed per
changed bit, plus commit. The counter demo usually takes a few saves per batch;
a program rewriting most of memory can require up to 134,242. Visually hidden storage
inputs hold their native checked state.
There is no disk persistence. Reset/reload restores both banks to their defaults;
pause keeps a partial copy and displays the last committed source state.
HALT or faults hide continuation controls. The diagnostic instruction count
wraps modulo 2^16; emulated 8/16-bit state retains its usual widths.

The original counter cartridge executes LD A,[C000], INC A, LD [C000],A, JR.
One batch advances 32 loop iterations; regression tests reach 1,152 instructions,
including byte wrap, using native mouse/touch/keyboard input with page JS disabled.
Other tests cover partial saves, pause/reset, a later HALT after conditional
branches, all registers, VRAM copied then read back, traps and counter width.

Before the scroll-storage experiment below, experiments with alternating animation
names, forced keyframe invalidation and long-duration/delayed transition banks
did not yield a reliable feedback latch. The manual mode uses ordinary HTML
control state instead of relying on animation snapshot behavior. It requires
real iOS validation independently of the previously confirmed Compatible mode.
A manual check with older WebKit 2083 also passed four batches (512 instructions)
using touch input; current WebKit and Chromium receive the full regression suite.


## Automatic scroll storage (build 06)

`/automatic/` uses the same 128 generic CPU stages, but replaces manual bit copies
with CSS scroll snapping and scroll-driven animations. No click sequence, script,
server request or precomputed ROM trace clocks the machine after Run.

There are two banks of 8,452 scroll cells plus one commit cell (16,905 total),
covering 8,591 CPU, memory and peripheral fields. Adjacent physical RAM bytes
share one 16-bit cell; CPU reads and writes remain byte-addressed. Each cell's native vertical scroll offset stores an integer. A marker
is positioned at the desired value in pixels; mandatory scroll snapping moves
the offset to it after layout. A named scroll timeline reads the offset into a
local registered numeric property on a grouped reader above the CPU. Scroll range and animation
range match (255 for a byte, 65,535 for ordinary words, 1 for a bit). Packed
WRAM/VRAM use 65,536 to retain an activation flag with the word. Explicit rounding
removes small interpolation errors observed in WebKit. Initial values are encoded
as zero offsets, including PC 0100, so no scripted initialization is needed.

A separate scroll cell stores which bank is selected. The selected bank is immutable
while the CSS pipeline executes from it. Result markers move in both banks, but snapping is disabled on the source
bank. Only the inactive bank can copy them. CSS compares **every** returned register and memory value to the output;
the selector flips only after they all match. Then the next batch executes from
that committed state. This handshake uses data readiness rather than a timed
copy interval. HALT and faults must commit before they disable subsequent writes.
The UI reads the committed source, never a partially copied destination.

Run enables writes and re-snapping. Pause disables both, retaining offsets and
the last committed state (a queued layout/timeline sample may settle first).
Reset navigates to a fresh document. Bookkeeping wraps at 2^16, independently of
8/16-bit emulated values. The DOM has a constant number of stages and cells.

The timeline scope lives on `body`, outside the animated reader: putting scope
and reader on the same element failed in tested WebKit. Storage cells remain
laid out at a fixed viewport position, transparent, excluded from pointer input,
the tab order and the accessibility tree. `display:none` would deactivate the
timelines. Page scrolling must not write these cells. Scroll anchoring is disabled;
this design uses snap re-alignment, not anchoring.

The UI gates on scroll-timeline, timeline-scope, CSS math and style-query support,
then checks real instruction progress at startup. Syntax support alone does not
establish working storage. A first-instruction trap takes precedence over the
startup warning. Older browsers can use compatible/manual modes. Tests run with
page JavaScript disabled on desktop/mobile Chromium and Linux WebKit 2388;
these do not certify Safari/iOS behavior or guarantee full-speed execution.
The user subsequently confirmed that the automatic counter keeps counting in
their iOS Chrome setup. Browser/OS versions were not supplied; pause/resume,
other ROMs and this new addressing milestone are not yet device-confirmed.
A separate check with older WebKit 2083 rejects the missing timeline features,
leaves the automatic clock disabled, and successfully runs the checkpoint fallback.

Relevant specifications: [re-snapping after layout changes](https://www.w3.org/TR/css-scroll-snap-1/#re-snap)
defines snap retention when content moves. WebKit's [scroll-driven animation guide](https://webkit.org/blog/17101/a-guide-to-scroll-driven-animations-with-just-css/)
describes named timelines and scope. Their combination as CPU storage is an
experimental design validated by our state-transition tests, not a claim that
every browser must support arbitrary CSS feedback reliably.


## Register pairs and indirect addressing (build 07)

The CPU now implements 127 unprefixed opcodes. The 43 additions are `LD rr,d16`,
`INC/DEC rr` and `ADD HL,rr` for BC/DE/HL/SP; `LD SP,HL`; `JP HL`; loads/stores
between A and [BC]/[DE]/[HL+]/[HL-]; all register/[HL] byte transfers;
`LD [HL],d8`; and `INC/DEC [HL]`. Pair operations split a wrapped 16-bit result
into simultaneous high/low writes from the old state. SP is an independent
16-bit state word retained by every storage mode. Initial SP is zero, consistent
with our other zeroed registers rather than a boot-ROM register image.

The decoder separates immediate words from the effective data address. Its
memory bus selects a read value, write value and write-enable from the opcode.
Embedded ROM bytes can be read as data; only existing RAM C000–C03F and VRAM
8000–800F are writable. Reads outside those regions and the supplied ROM bytes
trap. Writes to ROM also trap, with no MBC behavior yet. A rejected access leaves
PC, registers, flags, memory and the instruction count unchanged while setting
fault. In particular, a failed [HL+] or [HL-] access does not update HL. This is
the experiment's explicit unmapped-access policy, not an emulation of the full
hardware memory map. Instruction fetch remains ROM-only.

The original tile image is now embedded after the cartridge's HALT instruction.
HL reads its 16 bytes with post-increment, DE writes them to VRAM, and B controls
the loop. This takes 84 instructions and halts at PC 010F. Python encodes the
ROM/data layout; it never performs the copy or generates its execution trace.

New ROM cases cover each indirect register transfer (including H/L aliasing),
word wrap, flag preservation/carries, post-update boundaries, ROM reads and
rejected writes, read-modify-write flags, and JP HL. A 344-instruction automatic
case fills all 64 RAM bytes through a pointer, then copies the last 16 backwards
to VRAM across bank swaps. A manual checkpoint case retains SP FEDC and HL
across the 128-step boundary. No new RAM capacity or stack operations are claimed:
At this stage PUSH/POP/CALL/RET, signed SP arithmetic and `LD [a16],SP`
were unimplemented; build 08 adds them.

Semantics reference: [RGBDS Game Boy instruction manual](https://github.com/gbdev/rgbds/blob/master/man/gbz80.7).
Instruction sizes were also checked against [gbdev's opcode data](https://github.com/gbdev/gb-opcodes/blob/master/Opcodes.json).


## Stack and subroutines (build 08)

The CPU implements 152 unprefixed opcodes. The 25 additions are PUSH/POP for
BC/DE/HL/AF; unconditional and NZ/Z/NC/C CALL/RET; conditional JP; ADD SP,e8;
LD HL,SP+e8; and LD [a16],SP. POP AF clears F's low nibble. Signed SP operations
clear Z/N and derive H/C from the low nibble/byte addition using the immediate's
unsigned byte, including when the signed displacement is negative.

Two adjacent memory lanes transfer words in a single instruction transition.
The low byte occupies the lower address. PUSH and CALL store at old SP-2/SP-1;
POP and RET read at old SP/SP+1. Addresses and SP wrap at 16 bits. CALL pushes
PC+3, and RET uses the actual word read from memory. Untaken conditional calls
and returns advance normally without reading, writing or validating the stack.

Both addresses must pass the existing memory policy before *any* state commits.
If either byte is unmapped or a write targets ROM, the instruction traps with no
partial write, SP change, register/flag change or PC/tick advancement. This is
an instruction-level diagnostic policy, not cycle-level bus fault emulation.
A valid RET to an unmapped instruction address does commit its pop, then faults
on the next fetch. RAM is still only C000–C03F and VRAM 8000–800F; there is no
special stack memory or automatic SP initialization. RST, RETI and interrupt
semantics remain absent. The ROM layout still starts at 0100, with no vectors.

Stack lab calls an outer subroutine four times. It saves BC, increments A,
calls an inner subroutine that increments A and clobbers BC, restores BC and
returns. Main checks the result and writes the success marker. It takes 52
instructions and restores SP to C040. The same embedded program is available
in all four modes. A separate test pauses the generic pipeline at 128 while
live stack frames remain in RAM, then verifies POP/RET after actual automatic
and manual bank transfers. Test fixtures also exercise independent byte-order
expectations, POP AF masking, taken/untaken conditions, SP arithmetic and
rejected partial transfers with page JavaScript disabled.

## ROM loading boundary

HTML's [`input type=file`](https://html.spec.whatwg.org/multipage/input.html#file-upload-state-(type=file))
can select a local file and submit it through a form. It does not expose its
binary contents as HTML attributes or CSS values. CSS
[`attr()`](https://drafts.csswg.org/css-values-5/#attr-notation) reads attributes,
not file bodies. The [File API](https://www.w3.org/TR/FileAPI/) supplies scripted
access to those bytes. Computational expressiveness does not provide this I/O.

A direct browser-only "Load ROM" feature would therefore need a small JS importer to encode
bytes for the CSS machine. Emulation could remain CSS, but the application
would no longer have a zero-JS runtime. Alternatively, a native HTML form could
upload the file to a converter that returns generated HTML/CSS, preserving a
script-free browser while introducing a server component. Build 09 implements this conversion approach as an offline command and a native
HTML form. The form is permitted only on converter routes; runtime scripts
remain forbidden. Offline conversion keeps the generated page self-contained.
Import alone would not make commercial ROMs run: instruction coverage, the
memory map, cartridge banking and hardware support are still incomplete.


## Offline and server conversion (build 09)

`tools/convert.py` is the shared converter. It validates byte count, cartridge
layout and practical CSS size, then feeds bytes to the existing generic CPU
builders. The input is never executed or translated into an execution trace.
All styles are inlined into one HTML document, with escaped metadata, a SHA-256
fingerprint, the conversion caveat and hardware limits. Imported programs show
HALTED, never the built-in diagnostic's TEST PASSED marker.

Imported ROM lookup now has an explicit base and range: full cartridges map file offsets
0000–7FFF; raw diagnostics map at 0100. The most frequent byte is encoded as the
lookup default and exceptions as address selectors. This preserves every byte,
including padding. Range checks distinguish mapped padding from an unmapped
fetch; RAM and VRAM still override only their separate mapped addresses. This
is data compression, independent of the program's execution path. It does not
add cartridge banking, interrupt vectors/RST semantics, a boot ROM or new RAM.
Small built-in cartridges retain their original direct lookup expressions:
their automatic-stage dependency graph stays unchanged and is timing-sensitive.
Sparse imported cartridges use the compact direct representation and may run slower.
Dense imports use the paged representation described below.

`tools/server.py` accepts bounded multipart uploads or the generated page's
native reset form. It returns inline HTML or an attachment. Online Reset posts
an embedded base64 copy back for conversion; Run/Pause never call the server.
The download/CLI variant instead reloads its local file and has no server reset
form. No upload/session database, reusable artifact URL or cross-user cache is
created. The server has two bounded Gunicorn workers behind nginx; uploads and
temporary output use memory only in deployment. Filenames are display text,
never paths. Native forms use same-origin Referrer-Policy so browsers supply an
Origin header; cross-origin POSTs are rejected. All responses forbid scripts.

Tests cover original full-ROM execution, offset 0000, the second unbanked ROM
window, 7FFF, mapped zero padding, raw programs, continuing/trapping CPU state,
native form reset, download and offline file execution with page JS disabled.
Unit tests cover unsupported layouts, upload parsing/limits, metadata escaping,
no-overwrite CLI behavior and data preservation. See [usage and limits](CONVERTER.md).

## 8-bit ALU and independent conformance (build 10)

The base decoder now implements 228 opcodes. All ADD/ADC/SUB/SBC/AND/XOR/OR/CP
register, immediate and `[HL]` forms use a shared operand/result network. The
bitwise paths combine eight numeric bit extractions; Python emits expressions
but never evaluates a ROM program. Carry and half-carry use the old accumulator,
operand and input carry. CP changes only flags. Memory forms reuse the ordinary
read validation, so an unmapped operand traps without changing PC, flags or A.

DAA derives its correction from old A/N/H/C; subtraction uses only the H/C
corrections. It recomputes Z, preserves N, clears H and returns the adjusted C.
Accumulator rotates always clear Z, unlike the future CB-prefixed forms. CPL
preserves Z/C; SCF and CCF preserve Z and clear N/H. Semantics are checked against
[RGBDS's instruction reference](https://rgbds.gbdev.io/docs/gbz80.7) and external
expected-state fixtures described in [compatibility evidence](COMPATIBILITY.md).

`tools/conformance.py` emits independent one-instruction feed-forward cells
using the production `machine()` and `portable.storage()` generators. Each
cell's input ROM bytes and initial registers are numeric CSS data fixed before
loading. Expected results are never passed to the browser page. The tests read
state with page JavaScript disabled, covering both CSS calculation paths where
supported. The adapter relocates PC and `[HL]` memory for our restricted map;
it does not test bus cycles or the upstream suites' full ROM harnesses.

An original ALU lab exercises the new instructions through real program flow
and visible success/failure. Separate end-to-end programs validate flags across
automatic and manually copied storage banks. ROM conversion retains the same
cartridge validation, privacy behavior and explicit external-conversion caveat.


## Build 11: CB decoding

The base decoder selects CB as one two-byte instruction. The second byte splits
into group, operation/bit index and register index. Shared CSS expressions
compute rotates, shifts, nibble swaps and bit masks; the generator never executes
those instructions. Register destinations use the old state, including H/L.

BIT leaves its operand unchanged and validates only readability. Other `[HL]`
forms require writable memory even for a no-op SET/RES. The common invalid-access
gate suppresses every state write on failure. The prefix also validates that its
second byte is mapped ROM, so a truncated raw upload cannot execute a synthetic
FF suffix. A CB instruction increments the instruction counter once; this is
still not a cycle-accurate bus model.

The conformance adapter retains upstream final memory for CB writes, with 32
vectors for each of 256 opcodes. Four groups keep browser test batches bounded.
The Bit lab and bank-boundary tests exercise the complete execution and storage
paths, including a CB memory instruction at slot 128.


## Build 12: restart vectors and high RAM

RST pushes old PC+1, low byte at old SP-2 and high byte at old SP-1, then jumps
to its fixed vector. Both stack lanes must be writable before any state commits.
LDH immediate and C-indexed forms address FF00 plus their unsigned operand.
Only FF80–FFFE is currently mapped there; I/O and IE still trap explicitly.

All 127 HRAM bytes join the ordinary memory state, including generic byte/word
loads, CB read-modify-write, stack accesses and both retention banks. The manual
banks store 1,770 bits each (3,542 inputs including commit/power); automatic
mode has 441 scroll cells. The complete-bank readiness condition includes every
new byte. Group/slot checkpoint selectors also cover the last HRAM bit.

The larger retained state and mapped-RAM fetches increase browser work. On
shared test runners, two automatic batches can take more than two seconds, and
manual stack-frame copying can exceed two minutes. Tests allow longer bounded
waits while retaining exact state and partial-copy isolation assertions. These
are correctness checks, not a game-speed benchmark.

Instruction fetch uses the same ROM/RAM mapping as data reads, so programs can
write and execute code in HRAM, the current work RAM window or VRAM. An explicit
validity gate checks exactly the instruction's one, two or three bytes before
retirement, even for an untaken conditional branch. This is essential because
FF is now a valid RST 38: the lookup's unmapped placeholder must not act as an
instruction. Missing bytes trap without changing PC, ticks, registers or memory.
This remains instruction-level behavior, without hardware bus-cycle timing.


## Build 13: interrupt control and instruction-boundary delivery

The CSS CPU retains IME, a one-instruction EI delay latch, a one-fetch HALT-bug
latch, IF and IE. This expands automatic storage to 225 words / 451 scroll cells
and each manual bank to 1,789 bits / 3,580 total inputs including commit/power.
IF is initialized to E0; writes retain low five bits and reads force the upper
three to one. IE retains eight bits but dispatch considers only the low five.

Pending requests are the low-five-bit intersection of IF and IE. With IME set,
the lowest set bit selects vector 40/48/50/58/60. A synthetic internal operation
uses the same atomic stack-write path to push current PC, clears the selected
IF bit and IME/delay, then jumps. It runs before fetching an instruction, even
if current PC is unmapped. It consumes one pipeline stage without incrementing
`ticks`; the 128-stage batch therefore retires at most 128 instructions.
The synthetic operation is not counted as a supported opcode.

DI cancels both IME and scheduled EI. EI schedules enable after the next retired
instruction; another EI does not postpone a previous enable. RETI enables at
retirement. Failed fetches/accesses leave these latches unchanged. Sleeping
HALT blocks retirement only while no enabled request is pending. With IME off
and a request already pending, HALT instead sets a one-use fetch latch. Opcode
fetch still reads PC, while operands, sequential PC and return-address math
use PC minus that latch. Interrupt entry also uses the adjusted return PC for
EI→HALT. Both paths consume the latch exactly once.

The automatic copy gate examines pending requests in the immutable source, so
a halted source with a request can still commit its resumed result. Tests seed
such states only before page load. There are no asynchronous hardware sources
yet. Interrupt entry remains atomic rather than five M-cycles; stack writes to
IE/IF do not reproduce the hardware's cycle-by-cycle cancellation races.


Continuous-counter inspection is expensive in Chromium: the same local probe
on 0.11 and 0.12 measured approximately ten seconds per running computed-style
read and twenty seconds for a native Pause input. Shared CI exceeded a fifteen-
second read deadline. Counter progress checks allow thirty seconds per read and
seven minutes for the repeated pause/resume scenario, preserving exact state,
no-inspection progress, and bounded-stall assertions. Finite interrupt programs
retain their shorter deadlines.


## Build 14: instruction-duration accounting

`tools/timing.py` emits `--duration` in T-cycles from the current opcode, flags
and CB operand kind. `--tcycles` adds that duration modulo 65,536 through the
same successful-transition gate as registers and PC. Interrupt entry adds 20
while `ticks` remains unchanged; HALT entry adds 4, then freezes until wakeup.
The counter records accepted CPU work, not wall time or a bus-level timeline.
Atomic fetch/transfer failures leave it unchanged. No Python executes a ROM.

This adds one 16-bit retained word: 226 state fields, 453 automatic scroll cells,
1,805 bits per manual bank and 3,612 native inputs including commit and power.
Every mode uses the same 16-bit cycle wrap. The complete-bank readiness
handshake includes the cycle word; partial manual copies cannot affect the
active result. The public Machine inspector exposes the count and its limits.

Existing SM83 fixtures now compare durations from their upstream M-state arrays.
A separate timing-only set retains one raw record per observed duration for all
242 non-HALT unprefixed instructions, including both conditional outcomes.
A third immutable ROM-byte slot lets those fixtures exercise 16-bit immediates.
Their operands are adapted to mapped addresses; expected cycle totals remain
outside the page. Original tests cover interrupt entry, HALT, traps, wraparound,
retention and the 24-instruction / 196-T-cycle diagnostic. Full bus ordering,
HALT idle clocks, register-write races and peripheral clocks remain future work.


## Build 15: timer circuitry and HALT waits

`tools/timer.py` emits six generic M-cycle lanes. Each lane advances the divider
by four T-cycles if selected by the current instruction's duration, computes a
selected-bit falling edge, updates TIMA or performs the previous lane's pending
reload, and accumulates a timer request. The current operation remains atomic;
these lanes are timer circuitry, not CPU bus micro-operations. Data reads use
the last active lane. Final-boundary writes apply DIV/TAC edge effects and
TIMA/TMA reload rules. IF acknowledgement precedes a timer request; explicit
CPU IF writes then win. See the compatibility report for the remaining races.

DIV's high byte is retained as FF04; `div-low` supplies the lower eight bits.
FF05–FF07 retain TIMA/TMA/TAC, with one `timer-reload` bit for the next M-cycle.
All generated phases are multiples of four; fixtures must use aligned seeds.
The `clocked` bit records accepted CPU or timer-only progress, so the startup
check can distinguish a working timer wait from a stalled scroll-storage bank.
These seven additional fields produce 233 state fields, 467 automatic scroll
cells, 1,847 bits per manual bank and 3,696 total native inputs.

Sleeping CPU state is unchanged during a timer-only lane, including `ticks`
and `tcycles`. Timer-enabled or reload-pending HALT sources remain eligible for
a complete automatic bank commit. Manual controls remain available while an
event can resume execution. The display says WAITING for that state. When no
live timer/reload or enabled request remains, HALT becomes quiescent and all
clocks stop. Faults and user Pause also freeze timer state. The original Timer
lab runs within one batch; the boundary fixture places HALT and overflow at
stage 128, then transfers the pending reload before servicing the timer.

Mooneye fixture assembly uses a strict whitelist, retains the original test
body, copies expected registers from upstream assertions and substitutes only
the result harness. Full CPU state, flag and duration conformance checks remain
separate; they have not been replaced by timer-only expectations.


## Build 16: disconnected serial and output retention

`tools/serial_io.py` emits SB/SC and transfer state. `serial-live` joins timer
activity when deciding whether a halted stage advances four T-cycles. A 9-bit
phase counts accepted clocks; an operation is at most 24 T-cycles, so it can
cross at most one 512-T-cycle serial edge. Each edge shifts SB left with a high
input and accumulates the outgoing MSB. The eighth edge clears SC bit 7,
requests IF bit 3 and appends the accumulated byte to a fixed 16-byte log.
Explicit CPU writes occur after that boundary. SC writes reset transfer
progress. External clock selection supplies no edges. See the compatibility
report for the intentionally unmodeled divider coupling and active-write races.

The serial request is ORed with the timer request after IRQ acknowledgement;
an explicit IF write still wins. Data reads use clocked SB/SC/IF values. Fetches
use the old bank, as before. All new state participates in the full-bank copy
handshake: 256 fields, 513 scroll cells, 2,032 manual bits per bank and 4,066
native inputs. Phase uses nine bits, bit count three, output length five and
completed-byte count sixteen. The bounded log and partial outgoing byte use
ordinary eight-bit cells. Custom counter styles render fixed ASCII/hex tables;
ROM bytes never become markup. No runtime JS or server emulation is involved.

The original Serial lab sends two bytes with real waiting. Seeded boundary
fixtures isolate completion/IRQ dispatch, output eviction/count wrap and a
partially shifted byte with a nonzero sub-bit phase. Seeds are generation-time
inputs, not accelerated serial clocks or execution traces. Converted programs
also poll the actual SC completion bit in online and file:// runs.

## Paged ROM selectors (0.16.0)

Above 1,024 exceptional bytes, ROM data is partitioned into absolute 256-byte
pages and little-endian 16-bit byte pairs. Each page selects one of at most 128
pairs, using its own frequent-pair default. Identical pages reuse a selector.
Five independent combinational readers serve opcode, two immediate and two
data lanes; each computes its page, pair offset, packed value and byte. All
intermediates are non-inheriting registered integers local to each stage,
preventing a monolithic expanded CSS
expression. They are recomputed from the live address, never stored in a bank.

The existing validity gates still distinguish mapped ROM from absent bytes;
internal pair padding does not make a missing raw operand readable. RAM and I/O
overrides remain separate, including ROM/VRAM word reads and IE-to-ROM fetch
wraparound. Dense encoding is entirely data-driven, with no reachable-code
analysis, CPU execution or precomputed trace. Small cartridges retain their
previous expressions and all four storage engines retain their existing bank
sizes. Tests cover worst-case output budgets and identical-page compression.

Dense conversion is restricted to the three feed-forward modes. Streaming
retains its prior 1,024-exception cap: a shared Chromium runner failed to
initialize its animation state with the large lookup graph. Native decoder
probes still verify individual lookups; they do not establish reliable streaming
storage. The converter reports the unsupported combination explicitly. The
0.19.0 storage replacement retains this conservative import cap until dense
Streaming documents receive separate end-to-end coverage.


## Work RAM and echo aliases (0.17.0)

The physical work RAM window expands from 64 to 256 bytes, C000–C0FF. Echo
addresses E000–E0FF access those same bytes; they do not add retained state.
[Pan Docs](https://gbdev.io/pandocs/Memory_Map.html#echo-ram) specifies the full
E000–FDFF alias of C000–DDFF. The remaining physical work RAM is still
unimplemented, so its echo addresses trap too. OAM at FE00 never aliases WRAM.

Arithmetic membership selectors coalesce adjacent allowed addresses into inclusive
range gates, preserving gaps. Data selection stays byte-addressed. This avoids
repeating a permission comparison for every RAM byte at each pipeline stage.

Five registered bus-address intermediates normalize the opcode, two immediate
and two data lanes independently. PC, SP and HL retain their logical addresses,
including CALL return addresses and post-increments. The existing two-lane
validity gate still rejects an entire word operation if either byte is absent.
Writes select the canonical physical byte, so CB operations, stacks, interrupt
entry and executable RAM all share the same storage. Peripheral writes keep
their existing I/O addresses and ordering.

The 192 added physical bytes expand each complete bank to 448 fields: 897
scroll cells total, 3,568 manual bits per bank, and 7,138 native inputs including
commit/power. Every added byte participates in copy readiness. Tests fill all
256 bytes with distinct values across automatic batches and save new edge bytes
through native manual inputs while checking source-bank immutability. Larger
banks cost browser work and can make manual copying slow; full 8 KiB WRAM is
not claimed. The converter still never executes ROM instructions.


## Compact automatic RAM storage (0.18.0)

Automatic mode combines adjacent, even-aligned physical RAM bytes as
`low + 256 * high` in a single scroll cell. The 399 RAM/VRAM/HRAM bytes become
199 pairs and one unpaired byte. Other CPU/peripheral fields retain their
existing cells and widths. Both banks now use 499 cells including commit,
down from 897 (about 44% fewer). The CPU pipeline still has 448 byte/register
fields; the mapped work RAM remains C000–C0FF with its echo aliases. Manual
checkpoints keep 3,568 bits per bank and 7,138 inputs.

A cell stores the offset from its packed initial value modulo 65,536. Timeline
readback is explicitly rounded, the initial value restored modulo 65,536,
and each byte extracted before seeding the CPU. Registered intermediate words
prevent repeated expansion of that decoding expression. The final HRAM byte
FFFE stays separate from IE at FFFF; I/O, timers and serial state are never
paired. The compiler encodes state layout and initial values, never CPU steps.

Readiness compares every packed result against the inactive bank. Because two
8-bit bytes encode uniquely in 16 bits, equality covers both bytes before a
bank switch. Source immutability, pause/resume and final HALT/fault commit keep
the existing handshake. This version used the physical storage range 0–65,535,
like PC/SP and counters. The 0.23 WRAM/VRAM encoding below adds an activation
offset; current boundary tests reach 65,536 from zero and a wrapped nonzero
seed, then decode exact bytes through CPU instructions.

Original programs cover three-batch lane writes, nonzero initial words, both
byte extremes, echo access, cross-pair word stores, atomic boundary traps and
reset. Existing RAM/HRAM fills, executable RAM, stacks, interrupt, timer and
serial tests continue to inspect byte-level CPU state. Downloaded automatic
HTML runs offline without scripts or network requests. Reduced cells/styles
are a storage footprint improvement, not a game-speed claim or extra RAM.


## Full work RAM (0.19.0)

The complete C000–DFFF range is writable and executable. E000–FDFF aliases
C000–DDFF; DE00–DFFF has no echo. OAM was added separately in 0.28. CPU memory
state now uses 4,096 little-endian 16-bit WRAM words, retaining byte bus semantics.
A two-byte write computes both deltas from old state, validates both lanes, and
updates one or two physical words atomically. DFFF/E000 crosses to physical C000;
FDFF/FE00 became a valid cross-region word when OAM was added in 0.28.

Bounded stages decode on the read element, resolve data on its data child,
and commit on the following execute child.
Writes select each bus lane's addressed 256-byte page before updating its words.
Two sets of 128 local typed result slots materialize old-word plus byte deltas;
untouched pages inherit. Separate lane slots preserve both pages when a word
write crosses a boundary. This shared arithmetic path avoids both a flat
8,192-query table and eager conditionals on every word at every stage, and works
without CSS `if()`. Native reads optionally select a page before a word; range
membership uses compact numeric gates in both decoders. Streaming uses the same
words and scroll storage with one stage per commit.

Automatic readers group 32 storage units, with non-inheriting raw timelines.
They expose decoded source and inactive words to the CPU and complete-bank
handshake. A WRAM cell is hidden only when result, source and inactive word all
match its initial value, uniquely encoded at scroll offset zero. A later write
reactivates both cells. All 8,192 bytes still participate in readiness. The
0.23 encoding below supersedes this repeated hiding after a WebKit retention bug.

Manual banks retain 67,056 bits apiece (134,114 inputs including power/commit).
Only the targeted native input is rendered for fragment keyboard focus. Input and comparison selectors use separate stylesheets to stay within
Chromium selector limits. Differences
are folded in groups of 128 fields using reusable local typed helpers; group/slot
queries expose one save label. These large pages remain expensive, especially on
mobile hardware; no full-speed or real-device iOS claim follows from this change.
The controls use [`reading-flow: source-order`](https://developer.chrome.com/blog/reading-flow/)
to establish a native focus scope where supported. This preserves their order
while avoiding Chromium's long Tab traversal through hidden high-index save
links. Keyboard tests save both low and high bit indices and commit a full batch.

Single-instruction conformance documents retain only the declared C000–C03F
operand/stack window. Other WRAM begins at zero and is unobserved in these fixed
fixtures. Assertions check that all seeded and observed WRAM belongs to that
window. Expected results remain upstream data, never browser inputs. Production
and full-map tests always generate all 4,096 words. Separate original tests cover
all-byte retention, cross-page reads/fetches/stacks, echo ends, dormant-cell reuse,
nonzero seeds, offline conversion, and manual source-bank immutability.


On browsers with CSS `if()`, WRAM reads can use conditional selection; writes
use the same page-selected arithmetic slots in every browser. Tests force the
arithmetic read fallback separately, and single-step conformance disables read
acceleration so both decoders remain independently checked.
Automatic raw timeline slots and word-decoding helpers are reused locally rather
than registering a separate property for every scroll cell.

## MBC1 ROM address wiring (0.31.0)

Type-01 cartridges without external RAM accept matching power-of-two ROM sizes
from 32 KiB through 2 MiB. Three retained registers start at zero: five-bit
`mbc-bank`, two-bit `mbc-high`, and one-bit `mbc-mode`. The switched window uses
the low register with zero changed to one before disconnected address lines are
masked. On 1/2 MiB boards, the upper register adds ROM bank bits 5–6 in both
modes. Mode 1 also applies those upper bits to the 0000–3FFF window. Smaller
boards ignore the upper ROM lines; their registers still retain written values.
All five logical fetch/data lanes use the same wiring expression. Next-fetch
page queries use the committed mapper registers, while operands use old state.

Writes to 2000–3FFF, 4000–5FFF and 6000–7FFF update only their respective register.
Word-transfer validation stays atomic. Conflicting writes to one register use
the high-address byte last for LD [nn],SP and the low-address byte last for stack
writes. Crossing register ranges can update both registers. This is final-state
ordering, not individual bus timing. RAM-enable writes have no effect without
cartridge RAM; A000–BFFF remains unmapped.

Only MBC1 pages add these fields: six extra scroll cells or eight extra bits per
Manual bank. Complete-bank readiness includes all three. Exact header/length
validation preserves every ROM byte; there is no upload-byte limit. A 1 MiB
cartridge with matching nonzero logo/header bytes in bank 10h is conservatively
rejected as apparent MBC1M. This is a heuristic, not exhaustive multicart
identification or support for its different wiring. Larger dense documents can
still exceed browser/server resources.


## LCD timing (0.21.0)

`tools/lcd.py` emits a six-M-cycle combinational circuit sharing the timer's
accepted-operation clock and HALT idle steps. Four mapped registers and three
internal fields (`lcd-line`, nine-bit `lcd-dot`, one-bit `lcd-stat`) are retained
in every mode. Keeping internal line 153 separate from LY permits early LY zero
without entering mode 2 early. The signal latch preserves STAT blocking across
instructions and bank copies. The added state costs 50 bits per manual bank
and 14 scroll cells across both automatic banks; built-ins now use 67,106 bits
per bank / 134,214 inputs and 8,449 scroll cells. MBC1 still adds five bits per
bank / two scroll cells.

Clocked LCD requests join timer/serial requests after IRQ acknowledgement.
`hardware-if` is the pre-write read value; `lcd-final-if` then adds requests
caused by final-boundary LCD-register writes. This separation prevents CSS
cycles when an instruction both reads and writes I/O. Explicit IF writes win.
The converter only emits this generic circuit and ROM bytes; the browser
computes every transition. See [compatibility limits](COMPATIBILITY.md#lcd-timing-foundation-0210)
for the fixed-mode timing and deferred hardware quirks.

Manual UI queries now target the named `checkpoint-copy` container outside the
hidden controls. Pre-run accessibility inspection could otherwise leave Chromium
using a hidden ancestor for group 0 and suppress its save button after Run. The
LCD manual lab deliberately exercises that inspection before native copying.


## Background palette (0.22.0)

BGP uses the ordinary mapped-byte CPU path: one retained eight-bit field,
with normal read/modify/write and atomic access validation. It adds eight bits
per manual bank and two scroll cells: 67,114 bits per bank / 134,230 inputs,
and 8,451 automatic cells. Peripheral registers remain unpaired.

Tile pixels keep a non-inheriting `--color-index` distinct from `--shade`.
The two VRAM bitplanes determine the ID; CSS selects the corresponding two-bit
field of BGP to determine the shade. Both decoder modes use the same small
arithmetic palette selection before their existing RGB/native color mapping.
No image or execution trace is generated from the running ROM in Python.
BGP begins at zero; the tile ROM now writes E4 explicitly (86 instructions).
The palette lab changes it to 1B after a batch boundary without rewriting VRAM.
The tile viewer is independent of LCD enable/timing, not a frame scanout engine.


## Full video RAM (build 0.23)

All 8 KiB at 8000–9FFF are now byte-addressable for reads, writes and instruction
fetch. A000–BFFF remains an explicit unsupported-cartridge-RAM trap. VRAM has
no echo; the existing WRAM aliases are unchanged. LCD mode restrictions are
still absent. This supplies tile data and both map regions as memory, not a PPU.

The CPU stores VRAM in 4,096 little-endian words alongside 4,096 WRAM words.
Both use the page-first decoder and the same 256 typed write slots. Two-byte
accesses validate both addresses before either lane commits, including the
9FFF/A000 boundary. Only the first tile's 16 bytes are decoded for the viewer.

Automatic mode has 16,905 cells, with 128 words per reader. Packed WRAM/VRAM
reserve offset zero for a cell that has never activated. Offsets 1..65,536
encode one plus the word's difference from its initial value modulo 65,536.
Once either bank has a nonzero offset, both cells remain laid out permanently,
even when the data returns to its initial value. Repeatedly hiding and restoring
these cells could lose rewritten data in WebKit, including after HALT.

The typed reader decodes the source before seeding the CPU. Its existing
inactive alias carries the inactive offset plus 65,537 when the source is
active; no extra cells or inherited fields are needed. The copy target preserves
activation, and readiness checks the complete encoded offset before committing.
Regression tests leave execution unobserved for two minutes before checking
rewritten RAM and post-HALT retention with both zero and nonzero initial words.
Manual mode has 134,242 bits per bank (268,494 inputs including power/commit and eight joypad controls).
Reader groups of 128 and comparison groups of 512 keep the complete document
below the browser's nesting limit. Readers seed physical RAM and next-register fields without retaining a second source alias
for every word. Bank phase is non-inheriting; the named checkpoint-bank ancestor
supplies phase queries; input/copy selector tables are split into bounded stylesheets.
The user still saves every changed bit through native controls.

The original VRAM lab writes the last 16 bytes, completes the first 128 steps,
then reads them back into the tile viewer. It finishes at instruction 212.
Compatible mode leaves the viewer empty at the first batch boundary.

## Background memory view (build 0.24)

SCY (FF42) and SCX (FF43) are normal retained byte registers, initially zero.
The optional 160×144 view samples committed VRAM and register state. It uses
399 tile slots (21×19, including clipped edges) rather than one DOM node per
pixel. Each slot selects a map page and word, decodes its byte, selects one of
384 physical tiles, and draws eight CSS gradients from the two bitplanes.
Three elements per tile bound the DOM size. The view resets CPU-only inherited
properties at its boundary and reuses the CPU’s non-inheriting integer slots
locally to materialize shades before gradient evaluation.
The converter encodes data only; all map lookup and pixel decoding run in CSS.

LCDC selects 9800/9C00 maps and unsigned 8000 or signed 9000 tile addressing.
SCX/SCY wrap the 256×256 background; low bits offset the visible tile grid. BGP
maps color IDs to shades. LCD-off and BG-disabled blank independently of BGP.
This is a memory inspector, not a frame latch: window, sprites, raster effects,
startup delays and bus restrictions are not modeled by the view.

Tile boxes anchor both edges to the same grid. Gradient rows overlap beneath
the following row, with compensated positions; this prevents fractional-size
raster gaps without changing native pixels. Four opaque-view checks cover
fractional sizes and page origins in addition to the native pixel comparisons.

Grouped queries keep lookup tables small. The typed tile-index query uses
`calc()` normalization; Chromium otherwise missed computed signed-mode indices
above 256 despite displaying the expected integer in computed style.

Tests compare every pixel in ten independent 160×144 screenshots against
[Pan Docs tile data](https://gbdev.io/pandocs/Tile_Data.html),
[tile maps](https://gbdev.io/pandocs/Tile_Maps.html) and
[scrolling](https://gbdev.io/pandocs/Scrolling.html). Original CPU fixtures cover
scroll-register reads, writes, wrap and adjacent word/fetch lanes. A drawing ROM
checks continuation and retention in every mode; converter checks cover native
upload, offline execution and reset. These are component checks, not game or
whole graphics-ROM passes.

Automatic and Streaming display the background only while paused; running
shows CPU progress and a pause prompt. Continuous LCD idle batches with the
full live view exceeded WebKit’s 6 GiB browser cap, even with reduced DOM and
materialized shades. Compatible and Manual show their stable committed view.
This display gating never hides storage cells or changes CPU/peripheral clocks.
Continuous background updates remain a performance milestone.

## Joypad input (build 0.27)

FF00 stores bits 4–5 and reads an active-low four-line button matrix; bits 6–7
read high. Both selected groups combine on each line. The CPU retains the held
button byte and previous line nibble, and requests IF bit 4 on high-to-low edges.
CPU writes can change selection and cause a new edge. Explicit IF writes win
over concurrent peripheral requests, while acknowledgement precedes new edges.
Reads observe the sampled buttons; pause/fault/atomic access traps freeze updates.

Native checkboxes request a held-button byte outside the CPU pipeline. At a
continuation output, that byte replaces only the next input value being copied;
CPU stages continue reading the source bank's snapshot. The full readiness check
includes both input fields, so changing a control while saving cannot partially
commit input. A quiescent HALT can commit changed buttons even with IE/IME off,
then the next batch detects the line edge. No code runs in the browser to handle
buttons or write state. Manual inputs use the same snapshot rule with explicit
bit copying. Compatible mode has no retained continuation and no live controls.

Tests cover all 256 held masks and four selections, every selection-write byte,
line-edge combinations, CPU reads/word accesses, IF precedence, concurrent
hardware requests, native keyboard/touch changes, HALT wakeup, pause and manual
source immutability. This is a sampled digital model: switch bounce, settling,
SGB packets, STOP wake and sub-instruction input timing remain unimplemented.
References: [JOYP](https://gbdev.io/pandocs/Joypad_Input.html) and
[interrupt sources](https://gbdev.io/pandocs/Interrupt_Sources.html).

## Object attribute memory and palettes (build 0.28)

The CPU maps all 160 OAM bytes at FE00–FE9F and OBJ palette registers OBP0/OBP1
at FF48–FF49. The same generic fetch, data, stack and CB paths access OAM.
Echo RAM ends at FDFF: a word crossing FDFF/FE00 now spans two independent
regions. FE9F/FEA0 now commits its OAM byte while discarding the unused byte.

Automatic storage pairs OAM into 80 ordinary 16-bit scroll words; Manual stores
all 1,280 OAM bits plus both palette bytes. Together with existing state this
uses 16,905 scroll cells or 134,242 bits per manual bank. CPU byte semantics
and the complete-bank readiness check are unchanged. The inspector exposes
both palettes and the first/last OAM bytes.

OAM and OBJ palettes default to zero in both startup profiles. Physical OBJ
palettes are uninitialized after the DMG boot ROM, so this is a deterministic
choice. All palette bits round-trip; color index zero will be transparent in
the future sprite renderer. This milestone does not implement DMA, sprites,
mode-dependent OAM access, OAM corruption or revision-dependent unused-memory bus behavior.
See [OAM](https://gbdev.io/pandocs/OAM.html),
[palettes](https://gbdev.io/pandocs/Palettes.html) and
[boot state](https://gbdev.io/pandocs/Power_Up_Sequence.html).
## Inherited physical RAM (build 0.29)

The 128-stage pipeline no longer rebinds every WRAM/VRAM word at every read
stage. Bank readers seed canonical physical words once. Read-only instructions,
paused stages and failed accesses inherit those words unchanged.

A validated write computes local typed results on the execute stage. Its two
bus-page selectors propagate to the following read stage, where page queries
commit the changed 256-byte page or pages. Register latches continue using the
existing next-state scheme. Separate lane slots preserve word writes spanning
pages and echo boundaries, and a read-only instruction cannot resurrect a stale
next-word alias. Fixed conformance seeds use the same seed-property helper as
Automatic and Manual bank readers.

This changes CSS state propagation, not the CPU instruction set, physical RAM
capacity, retained-bank encoding or 128-step budget. Browser memory and timing
still limit practical execution; this alone does not establish playable games.


## Paged bus prototype (build 0.30)

Each instruction uses decode, data and execute elements. The decode element
fetches its opcode and operands; it also computes both data addresses, complete
access validation and clocked peripheral reads. The data element reads the
selected pages and calculates dependent ALU results and write-induced peripheral
changes. Execute commits state. A generation-time dependency closure assigns
expressions to the data phase and rejects data-dependent address validation.

Fetch-page selectors live on the preceding execute element or initial seed. They
use next-PC and next-HALT-bug state, canonicalize each echo address independently,
and translate ROM banks using the next mapper snapshot. Data-page selectors use
the current decode's old mapper state. A following RAM fetch therefore sees
writes retired by the previous instruction, including patched immediate bytes.

Each bus lane queries one physical 256-byte page, then selects one of 128 packed
words. ROM page rules reuse a fixed set of typed local results; registered
property count no longer grows with ROM size. Repeated ROM pages share rules,
and pages containing only the ROM's common fill use that mapped default. The
validity gates still reject unmapped fetches and protect atomic word accesses.

Automatic readers now group 128 words. Manual readers group 128 fields and
comparison stages group 512, leaving space for the extra CPU element while
preserving all 128 instructions and the complete retained state. Generated
current-map pages have maximum nesting depths 395 (Compatible), 464 (Automatic)
and 498 (Manual); browser parsing and memory limits still need regression
coverage. Manual groups stay small to bound sibling-selector work on native
bank switches. Readers and comparison nodes reuse the CPU write calculation
slots: they occupy disjoint elements, and the typed slots do not inherit. This
saves 512 global property registrations without changing retained state.
These changes do not add cartridge RAM, expand accepted mapper types,
or establish game compatibility.

## MBC1 cartridge RAM (0.32.0)

Types 02/03 declare 8 or 32 KiB RAM. The larger RAM wiring is accepted only
with ROM at most 512 KiB; 1/2 MiB ROM boards dedicate the upper address lines
to ROM and retain a single 8 KiB RAM bank. Type 01 still allocates no RAM.
All cartridge bytes are ordinary CSS state. Physical storage uses 16-bit
`cram65536` through `cram98302` words, outside the logical 16-bit CPU address
space so it cannot alias WRAM or VRAM. Each bus lane translates A000–BFFF
independently. Mode 0 selects bank 0; mode 1 selects the upper register only
on 32 KiB RAM. An 8 KiB chip always uses bank 0.

Writes anywhere in 0000–1FFF retain an enable bit: low nibble A enables,
anything else disables. Disabled reads return FF and writes retire without
changing RAM. FF is a deterministic approximation of open bus, not electrical
bus emulation. Word transfers preserve the existing atomic validation and
final-write priority. Both lanes use old mapper state; subsequent fetch pages
use committed state, including instructions executing from cartridge RAM.

The enable bit and every physical RAM word participate in the same retained
banks as CPU state. Automatic/Streaming use persistent scroll cells; Manual
uses native bit inputs. RAM is allocated only for cartridges that declare it.
Reader groups expand with state size to keep all 128 stages below the browser's
512-element nesting limit. With 8 KiB cartridge RAM, generated Automatic has
25,001 cells and Manual has 199,399 bits per bank (398,808 inputs with controls).
At 32 KiB these become 49,577 cells and 396,007 bits per bank (792,024 inputs).
These are large documents; physical browser/server resources still constrain
execution despite having no fixed upload-byte cap.

Battery-backed type 03 currently has exactly the same lifetime as type 02:
RAM lasts only in the page. Reset or closing it loses the save. Conversion does
not import saves, persist ROMs, or calculate initial RAM from game instructions.

For this larger map, the data and execute classes share one element after each
decode element. The dependency closure still separates address/clock validation
from data-dependent results. The complete batch therefore uses 256 CPU elements
rather than 384, freeing ancestor depth for narrower storage readers. Automatic
readers reuse the CPU's non-inheriting typed write slots for source/inactive
words on separate elements. No state or instruction is removed.

Complete-bank readiness is materialized in groups of 128 comparisons before
combining group results. Chromium discarded the former roughly 4 MB single
declaration for 32 KiB RAM, leaving readiness at zero. Each complete group now
evaluates to one; its typed slot defaults to zero so rejected expressions cannot
commit an incomplete bank. RAM activation flags remain part of every comparison.


## Unused DMG bus aperture (build 0.33)

FEA0–FEFF is accepted by all five independent CPU bus lanes without adding
storage. Reads, including opcode/immediate fetches, yield zero; writes retire
without updating OAM, work RAM or a hidden bank. FE9F/FEA0 and FEFF/FF00 word
transfers preserve the behavior of each lane. A word touching unsupported I/O
still fails atomically before either lane changes.

The mapped-address set is separate from retained MEMORY. A small range gate
selects the constant read value; the same gate applies to paged and arithmetic
bus reads. This avoids allocating 96 meaningless bytes in every storage mode.

This implements the **unblocked DMG** case described by
[Pan Docs](https://gbdev.io/pandocs/Memory_Map.html#fea0feff-range), matching the
current model's always-accessible OAM. LCD-based OAM blocking, its FF reads and
corruption effects, and the different CGB revision behavior are not implemented.


## APU control circuit

`tools/apu.py` emits CSS expressions, not a Python sound emulator. Raw latches
retain writes separately from read masks. The combinational clock phase observes
accepted CPU/HALT T-cycles and DIV reset; its NR52 status is available to data
reads without depending on CPU write values. Two later write phases apply the
instruction's ordered byte lanes. Final state is gated on accepted clock progress,
so pause, fault and rejected bus accesses preserve every APU field.

46 additional fields (346 bits) retain raw registers, 16 wave bytes, four length
counters, frame phase and sweep state. Base memory now uses 8,591 retained fields,
16,905 scroll cells, or 134,242 bits per manual bank. Peripheral bytes are not
packed with ordinary RAM. The wave length needs 9 bits and sweep shadow 11 bits.

The circuit includes power/reset behavior, writable-off DMG length loads,
read-only channel flags, DAC shutoff, triggers, frame/DIV length clocks, extra
length clocks, sweep shadow/reload, overflow and negate-clear behavior. It does
not emit waveform samples, envelope output, mixing or audio. Active wave RAM is
an unsupported atomic bus access, not unrestricted RAM. It remains accessible
with the channel disabled even when sound power is off.

References: [APU registers](https://gbdev.io/pandocs/Audio_Registers.html),
[hardware measurements](https://gbdev.gg8.se/wiki/articles/Gameboy_sound_hardware),
and [DMG boot disassembly](https://codeberg.org/ISSOtm/gb-bootroms/src/commit/443d7f057ae06e8d1d76fa8083650cf0be2cd0ae/src/dmg.asm).


## Timed OAM DMA

`oam_dma.py` retains FF46, the current source page, copied-byte index (0–160),
and a two-cycle pending-start counter. Generic CPU durations or HALT idle clocks
advance the old transfer until the pending counter expires, then advance the new
transfer. Each destination byte selects its last applicable write; a restart can
therefore update bytes from two source pages within one CPU operation.

Source pages translate through the existing mapper. ROM and RAM selector spaces
are separate, including large ROMs whose physical offsets overlap RAM addresses.
The old and new sources each use 40 registered, non-inheriting `syntax:"*"`
slots containing either four literal ROM bytes or a bounded expression over two
RAM words. Each byte is extracted directly from that expression into an integer
0–255. Do not materialize the packed expression as `<number>` or `<integer>`:
Chromium can serialize large calculated values with rounded digits, corrupting
low bytes. The expression slots never enter scroll or checkbox storage. Retained RAM
continues to use 16-bit words, and retained OAM uses individual bytes.

The two source tables are queried only when copying. OAM read/write timing uses
the CPU access M-cycle, including the earlier read of an RMW operation and the
two lanes of stack/word transfers. A DMA-register write itself retains the
existing final-instruction-boundary approximation. Unsupported non-HRAM DMA
conflicts trap before the CPU operation or peripherals commit; FF46 and the OAM
blocked-read/discarded-write behavior are supported explicitly.

Four retained fields add 26 bits: base storage is 8,595 fields, 16,905 scroll
cells, or 134,242 bits per manual bank (268,494 native inputs with controls).

## Display color arithmetic (0.39)

Background and object gradients share `display_color.shade_rgb`. BGP/OBP still
decode each pixel to an integer shade in 0–3. RGB channels use the change in
slope between the four fixed display colors instead of four equality gates per
channel. Integer arithmetic lands on exactly the same palette entries; masks,
priority, fractional-row overlap and the paused-view boundary are unchanged.

## Event-bounded HALT waits

Automatic and Streaming use a variable idle interval while the CPU is already
sleeping with no enabled interrupt pending. The earliest timer falling edge,
internal serial bit, LCD event, or APU frequency-sweep clock bounds that interval. A pending timer reload, DMA, newly
sampled joypad change or unsampled STAT signal limits it to four T-cycles.
Disabled peripherals impose no earlier event. The longest interval is four APU
frame periods (32,768 T-cycles); quiescent HALT still freezes as documented.

The interval ends on the first existing four-T-cycle sample of the event,
including for unaligned diagnostic seeds. One peripheral lane processes that
interval; the other five are inactive. Normal instructions, interrupt entry,
and the initial HALT instruction still use their original four-cycle lanes.
Timer overflow and reload therefore remain separate transitions; serial still
processes at most one edge. The APU counts up to four sequencer edges and two
length clocks, clamping each length at zero and clearing expired channel status
with a Boolean gate. The interval stops at the first step 2/6, so its nonlinear
frequency sweep still executes at most once. This preserves final state while
the CPU sleeps; audible envelopes and oscillators remain unimplemented and
would require additional event handling. With any STAT source enabled, LCD events include
every mode/line boundary and LY153 dot 4, preserving the shared STAT latch.
With all STAT sources disabled, the next LCD event is VBlank entry: intermediate
mode changes have no side effects while the CPU sleeps in this timing model.
The LCD computes its final line, dot, LY and mode directly, counting VBlank
crossings over the 70,224-dot frame without retriggering at frame wrap or when
starting exactly at line 144 / dot 0. Future scanline pixel capture or a window
row counter must add their own event bounds before using this optimization.
An already pending IE&IF takes the original wake path before any
idle advance, independently of IME. No instructions are executed in Python or
replaced with traces. Compatible and Manual preserve their bounded stepping.

The compact tests specify event times and results independently, then compare
all retained fields against repeated ordinary four-cycle CSS stages. The longer
APU cases also compare against CSS that processes one frame edge per step,
covering all eight starting phases, length expiry, sweep overflow and divider
wrap without executing peripheral clocks in Python. Long hops
that exceed the reference pipeline's DOM depth use literal complete-state
oracles; shorter differential cases cover multi-line VBlank entry, frame wrap,
LY153, unaligned phases and simultaneous APU events. A separate
native Automatic test compares all 12,695 fields with complete WRAM, VRAM and
8 KiB cartridge RAM after a real bank-crossing ROM, VBlank interrupt, CPU writes
and final quiescent HALT. A second full-map case crosses multiple APU edges,
reads NR52 with real CPU instructions, and powers down before the final stable
comparison. These are contracts of the existing approximate timing
model, not proof of sub-M-cycle bus accuracy or commercial gameplay.

Hardware references: [HALT](https://gbdev.io/pandocs/halt.html),
[timer reload](https://gbdev.io/pandocs/Timer_Obscure_Behaviour.html), and
[STAT/LY](https://gbdev.io/pandocs/STAT.html),
[interrupt sources](https://gbdev.io/pandocs/Interrupt_Sources.html), and
[LCD rendering periods](https://gbdev.io/pandocs/Rendering.html), and
[APU counters](https://gbdev.io/pandocs/Audio_details.html#div-apu). The four-cycle sample, fixed mode-3
length and disconnected serial phase remain the existing approximations.
