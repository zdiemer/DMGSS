# DMGSS agent instructions

Read the shared code-root AGENTS.md first. Work in the standalone DMGSS checkout,
never selfhosted's submodule. Keep this file and CLAUDE.md identical.

## Product contract

- Browser execution is HTML + CSS only: no scripts, event handlers, WASM,
  server-side emulation, precomputed execution traces or video pretending to run.
- Offline/server Python conversion and test-only JavaScript are allowed. ROM
  bytes may be encoded into generated HTML/CSS; disclose this conversion caveat.
  Never execute ROM instructions in the converter. CPU, memory and graphics transitions happen in CSS.
- Keep the Game Boy-inspired UI responsive, keyboard reachable and touch usable.
- Clearly label unsupported browsers and unimplemented hardware. Never claim
  game compatibility based on an animation or CPU-only diagnostic.
- Only include original or appropriately licensed ROMs/assets. Credit research.

## Delivery

- Automatic GitHub CI runs quick Python, syntax, hygiene and chart checks only.
  It uses one shared runner slot; superseded commits cancel their old checks.
  Preserve targeted real-browser validation for emulator changes. Quick green
  checks alone are not evidence of browser or game compatibility.
- Run the full Chromium/mobile/WebKit regression suite explicitly when preparing
  a release candidate: `gh workflow run browser.yml --ref main -f revision=<sha>`.
  One suite runs at a time, with at most two browser runners. Record the tested
  SHA and results; do not recreate an automatic full matrix on every stacked PR.

- Use a feature branch and PR for each cohesive milestone/fix. Run relevant
  checks, squash merge, delete the branch, then update the local main branch.
- Test real state transitions with page JavaScript disabled: all modes in
  Chromium, and compatible/checkpoint/automatic modes in WebKit. Test mobile and desktop layouts.
  Unsupported opcodes must trap visibly. Keep the 128-step batch limit explicit;
  Linux WebKit coverage is not real-device iOS certification. Checkpoint mode
  requires native user input for each copied bit; never imply automatic storage.
  Preserve grouped checkpoint display queries; large direct index queries failed
  in Chromium when copying the stack near the end of RAM.
- Automatic mode uses scroll offsets and a complete-bank readiness handshake.
  Keep its source immutable during copies, commit HALT/fault before stopping,
  and round timeline readback explicitly. No timed copy assumption or test-driven
  state writes. Scope timelines above the animated reader. Preserve fallback
  modes and the startup progress check; iOS certification remains separate.
- Preserve independent conformance data, pins and license notices. Expected
  results must come from upstream, never the implementation under test. Label
  relocated single-instruction fixtures separately from whole-ROM passes.
  Only native browser inputs drive end-to-end execution; test fixtures may seed
  initial state at generation time, never through runtime state writes.
- Keep README concise; track capabilities and remaining work in docs/ROADMAP.md.
- Addressing uses old-state BC/DE/HL pairs and a separate 16-bit SP. A rejected
  data access must not update pointers, flags, memory, PC or ticks. ROM data is
  immutable; supported MBC1 control writes affect its bank register only; retain explicit traps until the memory map expands.
- Word memory transfers validate both byte addresses before committing either.
  Untaken conditional calls/returns do not access the stack. POP AF masks the
  low nibble of F; signed SP arithmetic computes H/C from the unsigned low byte.
- CB instructions retire both bytes atomically. BIT is read-only; other memory
  forms validate writability even for no-op results. Truncated prefixes trap.
- Instruction fetch uses mapped ROM/RAM and validates every required byte.
  FF is RST 38, never a substitute for an unmapped fetch. HRAM ends at FFFE;
  JOYP FF00, Serial registers FF01–FF02, timer registers FF04–FF07, IF (FF0F), IE (FFFF) and LCDC/STAT/SCY/SCX/LY/LYC plus BGP (FF47), WY/WX (FF4A–FF4B) are mapped; other I/O traps.
- EI takes effect after the following retired instruction; DI cancels the delay,
  RETI enables immediately, and interrupt entry clears IME/delay. Preserve both
  latches and the HALT bug across banks. Pending low IE/IF bits wake HALT even
  with IME off. The HALT bug suppresses one fetch increment, including immediate
  addressing and CALL/RST return addresses. EI→HALT dispatch returns to HALT.
- Interrupt entry precedes opcode fetch, validates both stack bytes atomically,
  and does not increment the retired-instruction counter. IF upper bits read as
  one; IE retains all eight bits, only low five participate in dispatch. Keep
  instruction-level entry distinct from missing bus timing and hardware sources.
- Keep instruction ticks separate from T-cycle accounting. Successful steps add
  opcode duration modulo 65,536; interrupt entry adds 20 without a tick. Failed
  accesses and sleeping/paused/faulted states preserve the cycle count. Retain
  it atomically in every bank. The divider includes timer-driven HALT idle clocks;
  the CPU-work counter excludes them. This is not full bus timing.
- Timer lanes advance in 4-T-cycle units, up to six per accepted CPU operation.
  Automatic/Streaming HALT instead uses one event-bounded lane: stop at the next
  timer edge/reload, serial bit, LCD event or APU frame event,
  rounded to the existing four-T-cycle sample. Never cross an interrupt
  opportunity; pending IE&IF takes the original wake path. DMA, new input and
  unsampled STAT latch changes keep four-cycle steps. Any enabled STAT source
  retains every LCD mode/line/LY153 edge; with all sources off, bound by next
  VBlank and compute final LCD position without missing or repeating its IRQ.
  Add scanline/window-counter event bounds before implementing that hardware.
  Compatible and Manual
  preserve their original bounded-step behavior. Compare all retained fields
  with ordinary idle steps, plus independent event and IRQ timing assertions.
  DIV is the high divider byte; resets also clear its low byte. Preserve TAC's
  high read bits, DMG falling-edge glitches, the one-M-cycle reload latch and
  IF bit 2 requests. Data reads observe the final M-cycle; writes occur at the
  retirement boundary. Word transfers are still atomic, not bus-ordered.
- HALT waits continue while TAC is enabled, reload is pending, or an internal
  serial transfer is active, or the LCD/APU is enabled, including with
  IME/IE off. With no timer/reload/internal serial transfer/LCD/APU and no pending enabled interrupt, halt is
  quiescent and the experiment stops all clocks. Pause/fault/traps freeze timer
  state. Do not claim STOP/CGB, arbitrary T-phase or general bus-race accuracy.
- Keep timer state and the clock-progress latch in the complete-bank handshake.
  Startup detection must recognize timer progress even with zero instructions.
  Manual controls remain usable while HALT is waiting for a timer.
- Serial is disconnected DMG behavior: SC bits 1–6 read high, SB shifts MSB
  first with incoming ones, internal bits take 512 T-cycles, completion clears
  SC bit 7 and raises IF bit 3. External transfers never invent clock pulses.
  Each SC write resets the experiment's transfer phase/bit count; this is an
  explicit approximation, not DIV/serial alignment or active-write race accuracy.
- Clocked SB/SC reads precede final-boundary CPU writes. Timer and serial requests
  combine after IRQ acknowledgement; explicit IF writes win. Retain the partial
  byte, sub-bit phase and output log through the complete-bank handshake.
- Serial output records actual shifted-out bits only upon completion. Keep the
  log bounded to the latest 16 bytes, with exact hex and printable-text views;
  control bytes are marks, never HTML. Count wraps at 65,536 independently of
  log length. Imported ROMs never inherit TEST PASSED from output or RAM values.
- Run ./build.sh before ./upgrade.sh when image inputs change. Use a new image
  tag; keep Chart.yaml appVersion and values.yaml image.tag in sync.
  tools/build.py recreates output directories: never run it while a browser
  reads that worktree's dist. Image builds use their own isolated build context.
- Converter uploads stay request-local; temporary generated files use tmpfs in
  deployment and are removed on completion. Do not impose a fixed upload-byte cap. Keep hardware validation, escaped
  metadata, no-store responses, no runtime scripts, and no hidden ROM persistence.
  Test native upload/reset/download with JavaScript disabled, including file://
  execution. Imported ROMs must never inherit the built-in TEST PASSED signal.
- Secrets only through existing op:// references resolved at deploy time; never
  create values.local.yaml. Static deployment should need no application secret.
- Push app commits before moving the deployed selfhosted submodule pin.

- Imported dense ROMs use paged CSS selectors and exact 16-bit byte pairs.
  All bytes remain mapped data, including unreachable bytes and padding. Keep
  intermediates registered and non-inheriting so expressions stay local and bounded; share identical pages.
  ROM helpers are combinational, never retained CPU state. Preserve fetch/data
  range validation and RAM/I/O overrides at page, word and 16-bit wrap boundaries.
  The ROM ONLY 32 KiB, MBC1 32 KiB–2 MiB with supported RAM wiring, and 4 KiB raw bounds remain. Dense imports require
  Compatible, Automatic or Manual mode; reject dense Streaming conversions
  with a clear error. Its former animation banks did not initialize reliably;
  the scroll-storage replacement retains this cap pending dense-streaming coverage.
  Small/direct lookup graphs stay unchanged. Do not imply cartridge banking or
  whole-ROM compatibility merely because a dense file can now be converted.

- Work RAM is the full 8 KiB at C000–DFFF; E000–FDFF mirrors C000–DDFF.
  Canonicalize all five fetch/data bus lanes independently. PC, SP and pointers
  remain logical; DE00–DFFF has no echo. OAM occupies FE00–FE9F; FEA0–FEFF is an unused bus aperture.
  CPU storage uses 4,096 exact little-endian words. Keep byte semantics and atomic
  two-lane validation, including DFFF/E000 and FDFF/FE00 boundaries.
- Bounded stages decode on pipeline-read; the following element carries both
  pipeline-data and pipeline-execute classes to read operands and compute results.
  Data and execute expressions share an element but retain separate dependency
  phases. The next read element commits those results. WRAM/VRAM
  writes select a 256-byte page before its words; all other words inherit.
  Full production state is mandatory in every mode. Single-step conformance
  fixtures retain their declared C000–C03F operand window to bound test cost;
  preserve upstream expectations and separate full-map retention tests.
- Automatic mode has 16,905 scroll cells and grouped, non-inheriting raw timeline
  readers. Disable snapping on the source bank and whenever copying is disabled.
  WRAM/VRAM offset zero means never activated; 1..65,536 encode the word relative
  to its initial value. Once either bank activates a word, never hide its cells
  again: WebKit lost rewritten data after repeated display:none transitions.
  Readiness includes activation; decode through typed local readers before
  seeding the CPU, never inherit unevaluated arithmetic through its stages.
  Test zero/nonzero seeds and unattended post-HALT retention. FFFE and IE remain
  separate; peripheral fields are never paired.
- Scope Automatic/Streaming storage targets only behind NATIVE_SUPPORT. Resolve
  bounded target expressions against CPU output before resetting inherited RAM
  aliases below them. Browsers without native CSS conditionals retain the
  original marker calculations: applying the reset scope in Linux WebKit
  increased memory use. Query the named CPU-output container when hiding unused
  cells, and keep their scoped targets constant zero. Emit capture declarations
  before those conditional zero overrides. Once activated, cells must
  remain laid out, including after rewriting the seed value. Verify native and
  forced-fallback paths, all physical RAM bytes, and the largest cartridge RAM.
- Manual checkpoints use grouped native bit inputs, local numeric readers and
  a staged difference selector. Keep native pointer/keyboard behavior, source
  immutability during every bit save, and the 134,242-bit complete-bank check.
  Avoid inheriting unevaluated bit sums or thousands of raw animation values.
- Browser memory is a release constraint: run full-map probes in an isolated
  browser process/container with a hard memory limit, not beside the workspace
  agent. Consecutive full-memory pages need transition headroom: the WebKit
  Manual-to-Automatic probe peaked at 4.25 GiB; a dense 128 KiB Manual upload/reset
  sequence reached 5.24 GiB including its local converter, under a 6 GiB cap.
  Individual lab cases passed under 4 GiB, but Chromium exceeded that cap when
  opening dense ROMs after the Manual palette lab; the sequence passed under
  6 GiB with a 5.60 GiB peak. Check OOM counters as well as assertions.
  Keep document regression budgets and converter tmpfs/worker headroom; those budgets are tests, not upload limits.
- Keep optional CSS if() RAM reads behind feature detection and the math
  fallback testable. Writes use page queries and 256 local typed result slots
  shared by every CPU stage. Separate slots for each bus lane prevent cross-page
  writes from aliasing. Avoid flat per-word query tables or eager per-word
  conditionals: both overwhelm Chromium. Native reads select a page before a
  word; range membership uses compact numeric gates in both decoders. Single-step
  fixtures disable read acceleration so both decoders remain independently checked.
- Register small reusable calculation slots, not every input bit or timeline.
  Inactive manual bits must update only the comparison UI. Keep native sibling
  selectors (no :has), local raw-bit resets and separate input/copy stylesheets
  so large selector tables remain within browser limits.
  Name the checkpoint selector container and target it explicitly from the
  grouped page/slot/commit queries. Chromium can cache hidden page 0 after
  accessibility reads beneath powered-off controls; query a stable ancestor.
  Preserve the controls' source-order reading-flow scope: Chromium otherwise
  stalls on Tab traversal to high-index bits. Test native keyboard saves and commit.

- Streaming shares Automatic scroll banks but commits one generic CPU stage at
  a time, using the native conditional decoder. Gate it on CSS if() and scroll
  timeline support; preserve the real-progress startup check and pause/reset.

- MBC1 types 01–03 support matching power-of-two headers from 32 KiB to 2 MiB.
  Type 01 has no RAM; types 02/03 require 8 or 32 KiB, with only 8 KiB allowed
  above 512 KiB ROM. Retain the raw five-bit bank, two-bit upper register,
  and one-bit mode, initially zero. Adjust low bank zero to one before masking.
  At 1/2 MiB, the upper register extends the switched window in both modes and
  the fixed window in mode 1. Smaller ROMs ignore disconnected upper ROM lines.
  Translate all fetch/data lanes independently; RAM/I/O overrides stay logical.
  Reject apparent 1 MiB MBC1M repeated-header layouts rather than silently using
  normal wiring. Detection is conservative, not exhaustive multicart recognition.
  RAM-enable writes remain no-ops without cartridge RAM; A000–BFFF traps only
  when the cartridge has no RAM.
- Bank control writes commit only after complete access validation. For two
  lanes targeting the bank register, LD [nn],SP uses high-address data last;
  stack writes use low-address data last. This final-state ordering does not
  imply bus-cycle accuracy. Preserve bank selection through all storage modes.
- Pinned Mooneye MBC1 tables are independent expectations; do not regenerate
  them from the mapper. They establish bank-map results, not whole-ROM passes.

- LCD timing maps FF40/FF41/FF44/FF45, retaining all four registers plus internal
  line, nine-bit dot phase and the shared STAT signal. Fixed visible modes use
  80/172/204 dots; VBlank is lines 144–153. LY becomes zero at dot 4 of line 153
  without leaving mode 1. LCD enable starts immediately at line 0/mode 2;
  disable resets phase. LCDC starts off and STAT reads 84. These are documented
  approximations: no scanline pixel capture, mode-3 stalls, startup quirks, STAT-write glitch,
  special mode-2 VBlank request or VRAM/OAM access restrictions yet.
- STAT requests only on a rising edge of its ORed enabled sources. Preserve
  that latch across every bank; clearing IF while it stays high cannot retrigger.
  Clocked read values must not depend on CPU write data. Merge LCD write-induced
  requests after clocked IF reads, then let explicit IF writes win. Enabled LCD
  timing keeps HALT alive even with IE/IME off; pause/fault/traps freeze it.

- BGP (FF47) retains all eight bits and resets to zero; built-in tile ROMs must
  initialize their own palette. Decode VRAM color IDs before mapping BGP shades;
  background ID 0 is opaque. Preserve palette state through every bank and
  atomic traps. The tile viewer shows committed memory independently of LCDC,
  not scanline output. OBJ palettes retain bytes; committed-memory OBJ composition is supported. CGB palettes and mid-scanline effects remain absent.

- VRAM retains all 8 KiB at 8000–9FFF as 4,096 additional words, with byte
  fetch/data semantics and atomic two-lane validation. It has no echo alias.
  A000–BFFF is mapped only when the cartridge declares RAM; VRAM is currently accessible regardless
  of LCD mode. Do not claim mode-3 restrictions or PPU rendering.
- Keep automatic readers to 128 words and manual readers/comparisons to 128/512
  words so full-state pages remain below browser DOM-depth limits. Manual input
  selectors use the named checkpoint-bank ancestor for bank phase; chunk each
  table into at most 65,536 selectors per sheet. Preserve unique reader classes
  per group so browsers do not match the full bit table at every reader. Test
  native saves and commits. Readers seed canonical WRAM/VRAM directly and other next-state fields; avoid an
  extra inherited source alias per word. Bank phase stays local to its named
  container and the checkpoint UI.

- Background view is combinational committed memory, not a scanline capture.
  Keep both maps, signed tile data, SCX/SCY wrap, BGP and LCD/BG blanking covered
  by pixel comparisons. Preserve the typed tile-index calc() query normalization.
  The window overlay uses committed WY/WX and LCDC bits 5/6. Sprites are composed from OAM; raster effects remain unsupported. Converter display
  selection must survive native reset and work offline without runtime requests.
- Automatic/Streaming background views render while paused; running shows CPU
  progress. Live background updates during LCD idle exceeded WebKit’s 6 GiB cap.
  Keep display gating separate from retained storage and CPU/peripheral clocks.

- GB and ZIP uploads stream to anonymous request-local temporary files; close
  them on success, parse errors and conversion errors. ZIPs select exactly one
  regular .gb member; never extract archive paths or read unrelated entries.
  Validate cartridge header/length before decompressing the full selected ROM.
  Embed the selected ROM bytes (not the ZIP) for reset and offline execution.
  No fixed nginx/application upload-byte cap; physical memory/storage and
  supported cartridge hardware still constrain successful execution. Keep these
  distinctions visible until larger mappers and game compatibility are verified.

- Converter startup defaults to the existing diagnostic reset. The optional DMG
  profile initializes documented CPU and implemented I/O registers only; it never
  executes or bundles a boot ROM. For DMG ABC, F is 80 when header checksum 014D
  is zero, B0 otherwise. Preserve the profile through native reset and downloads.
  RAM/VRAM remain deterministic zero (no boot logo). Divider low=0 and internal
  LCD line153/dot4 are explicit phase approximations, not measured boot timing.
  Do not confuse a startup register profile with missing hardware/game support.

- JOYP retains writable selection bits 4–5; bits 6–7 read high and the low
  nibble is an active-low wired matrix. Retain the previous four lines, request
  IF bit 4 only on falling edges, and honor atomic bus traps and explicit IF
  write priority. Input/selection edges combine with timer/serial/LCD requests;
  a held-low line cannot retrigger after acknowledgement or IF clearing.
- Live button controls are native checkbox toggles in continuation modes. Their
  requested byte is sampled into the inactive bank at output, not read by CPU
  stages. Input changes must not replay the in-flight batch. Complete-bank
  readiness includes the held byte and line latch. Quiescent HALT permits input
  commits even with IE/IME off; pause/fault retain state. Manual users still copy
  every changed bit. Compatible mode has JOYP semantics but no live controls.
  Keep the batch latency and toggle behavior explicit; no switch bounce, SGB
  packets, STOP wake or physical input timing is claimed.

- OAM is 160 ordinary bytes at FE00–FE9F, with no echo alias. CPU fetch,
  byte/word and stack accesses obey the same atomic validation contract as RAM.
  FDFF/FE00 and FE9F/FEA0 are valid cross-region words. The latter discards the unused lane.
  Automatic pairs OAM bytes into 80 ordinary scroll words. Retain all bytes and
  OBP0/OBP1 through every bank. Palette registers retain all eight bits; sprite
  color zero is transparent in the committed-memory renderer. OAM and OBJ
  palettes start at deterministic zero, not a claim about physical boot values.
  OAM DMA is implemented below; mode-based bus restrictions and OAM corruption remain absent.
- The bounded pipeline inherits unchanged WRAM/VRAM words. Execute computes
  typed write results; the following read stage commits only the validated
  written page(s), using the previous stage's inherited bus-page selectors.
  Never reapply stale next-word aliases on read-only, paused or trapped steps.
  Use work_memory.seed_property for fixed fixture/bank seeds. Keep both write
  lanes independent and verify nonzero seeds, cross-page words, source-bank
  immutability and post-HALT retention in both browser engines.

- Paged bus reads query the physical page on an ancestor before selecting one
  word locally. Fetch pages use the previous execute/seed next-PC and HALT-bug
  state; data pages use the current decode's independent address lanes. ROM
  translation uses the old mapper state. Preserve self-modifying code, echo,
  page crossing and 16-bit wrap. Never encode an execution trace.
- Keep the decode/data dependency boundary explicit. Address validation, enabled,
  duration and clocked I/O reads cannot depend on data-phase write values. Only
  immutable ROM bytes are deduplicated; reuse local ROM result properties rather
  than one global property per physical page. Test full-map and dense imports
  separately from compact single-step conformance fixture ROM providers.

- MBC1 RAM starts disabled. Writes anywhere in 0000–1FFF enable it exactly
  when the low nibble is A; other values disable it. Disabled reads return FF
  (a documented open-bus approximation), and writes retire without modifying
  RAM. In mode 0 use bank 0; mode 1 uses the upper register for 32 KiB RAM.
  An 8 KiB chip ignores bank selection. Keep every physical byte and all mapper
  registers in complete-bank readiness; no aliasing with WRAM/VRAM. CPU addresses
  stay logical, physical cartridge storage uses cram65536–cram98302 words.
  Fetch pages use next mapper state, operands use old state. Tests alone may
  initialize physical bytes with m65536–m98303; imports never seed save data.
- Allocate cartridge RAM only when declared. Increase grouped reader/comparison
  widths as needed to keep all 128 CPU stages below the browser DOM-depth limit.
  Verify native copying and memory limits with both 8/32 KiB, including nonzero
  seeds. Type-03 RAM is session-only: reset/closing the page loses saves. Never
  claim persistent battery storage or playable games from mapper tests.

- Keep the complete 128-step CPU in two elements per instruction. Reserve shell
  depth before selecting storage reader widths; parser reparenting is a silent
  correctness failure. Automatic readers/output may reuse the CPU's typed,
  non-inheriting write slots only because these are disjoint elements.
- Bound Automatic readiness comparisons in groups. A completed group is one;
  the slot initial value zero must fail closed if CSS rejects an expression.
  Include every retained field and activation flag before committing a bank.
- Read docs/READER_EXPERIMENTS.md before changing bank readers. Selected-timeline
  rebinding corrupted input; split readback regressed WebKit memory even when
  its fallback wrappers were inert. Preserve input and page-transition coverage.
- Large cartridge RAM has substantial browser costs. The full 32 KiB nonzero
  Automatic retention fixture passed Linux WebKit at an 8.14 GiB container peak
  under a 10 GiB cap; fresh 6 GiB attempts failed. This is a resource measurement,
  not iOS certification or a promise that arbitrary games fit in that memory.
  The later 8/32 KiB sequence with APU/DMA and gated storage approached the
  10 GiB cap without an OOM kill; leave headroom for page transitions.

- FEA0–FEFF is an unused DMG bus aperture, not RAM. Reads and instruction
  fetch return zero; writes retire without storage or aliasing. Include the
  range in bus validity, never MEMORY/state allocation. Preserve independent
  word lanes at FE9F/FEA0 and FEFF/FF00 and traps at unsupported I/O.
  This is the unblocked DMG behavior consistent with current always-accessible
  OAM. Blocked reads, OAM corruption and CGB revision behavior remain absent.

- WY/WX (FF4A/FF4B) retain all eight bits, initially zero. Validate both lanes
  at OBP1/WY and WX/FF4C; the latter still traps atomically. Preserve these
  registers across every continuation mode, pauses, and native resets.
- The window memory inspector overlays opaque BGP-mapped tiles at WX-7/WY,
  using LCDC bit 6 for its map and bit 4 for tile addressing, independent of
  SCX/SCY. LCDC bits 7, 0 and 5 gate visibility. This is a paused snapshot,
  not the PPU's window row counter or scanline output. WX=0 fine-scroll and
  WX=166 monochrome quirks, mid-frame writes and fetch stalls are absent.
  Do not claim a hardware graphics test pass from snapshot pixel comparisons.

- APU bus reads apply register masks to raw latches; NR52 low bits derive from
  DAC/trigger, length and channel-1 sweep state. Power-off clears control latches
  and status, preserves wave RAM and DMG length counters, and ignores control
  writes except the four length loads. Word writes retain low/high LD [nn],SP
  and high/low stack order, after atomic validation. Never treat NR52 as RW RAM.
- APU frame events follow DIV bit-12 falling edges, including DIV reset. Length
  clocks at steps 0/2/4/6, sweep at 2/6; keep trigger reloads, extra length clocks,
  immediate/second sweep overflow and used-negate shutdown. HALT clocks the
  powered APU; pause/fault freeze it. All 46 fields belong in complete-bank
  readiness, including the 9-bit wave length and 11-bit sweep shadow.
- This is APU control, not sound output. Oscillators, envelope output, mixing,
  wave retrigger corruption and narrow active-wave RAM access windows remain
  unimplemented. Trap active wave-RAM data/fetch operations atomically instead
  of fabricating hardware behavior. Boot profile latches match the final chime;
  sequencer phase zero and zero wave RAM are explicit approximations.

- OAM DMA retains FF46, source page, index 0–160 and pending delay 0–2. The
  M-cycle after a write continues any old transfer; the following cycle starts
  the new 160-byte copy. Preserve partial/restarted copies across every bank,
  HALT idle clocks and pause/fault freezes. FF46 writes still occur at the
  existing instruction boundary; do not claim full CPU bus scheduling.
- DMA sources use current mapper wiring, including DMG E0–FF -> C0–DF aliases
  and disabled/absent cartridge RAM returning FF. Keep ROM and RAM physical
  selector spaces separate. Four-byte source slots use registered, non-inheriting
  `syntax:"*"` expressions over two RAM words or literal ROM bytes. Extract each
  byte directly: typed `<number>` and calculated `<integer>` intermediates can
  round low digits in Chromium. Keep these expressions bounded and local; they
  never become retained storage.
- During DMA, HRAM and FF46 remain usable. OAM reads FF and discards writes
  while occupied, using the correct read/write lane offsets; other bus conflicts
  explicitly trap pending arbitration support. LCD-mode restrictions, OAM
  corruption and live scanline output are still absent. Never claim whole upstream ROM
  passes from original component/retention tests.

- Object composition is a committed-memory snapshot, not a scanline PPU. Select
  the first ten Y-eligible OAM entries per row, including offscreen X entries.
  Resolve nonzero OBJ pixels by smaller X, then OAM index, before BG priority.
  Color ID zero is transparent regardless of OBP mapping. Honor 8/16 height,
  tile-index low-bit masking in 16 mode, whole-object flips and OBP0/OBP1.
- A behind-BG winner must still mask lower-priority objects. Its alpha mask
  contains the sprite plus a small BG/window copy with color ID zero transparent.
  Remove the old background where the window covers it, even at window ID zero.
  Rectangular masks avoid a Chromium antialias seam at the concave window cut.
  Keep running display gating and full OAM/palette retention through the view
  boundary; test raw-memory pixels and real CPU-authored uploads in both engines.
- Full Automatic object-view capacity needs a separate browser worker: its
  nonzero VRAM/40-object WebKit fixture exceeded 6 GiB, passed alone under
  10 GiB, then exhausted 10 GiB when another context loaded in that browser.
  Isolation makes capacity measurements reproducible; it does not resolve
  application page-transition costs. Keep these failures documented alongside
  passing smaller upload/reset cases. Never infer mobile gameplay from them.

- Automatic/Streaming HALT hops are bounded at 32,768 T-cycles and the first
  APU sweep step (2/6), counting intervening frame/length clocks exactly. Clamp
  length counters and use Boolean expiry gates; at most one nonlinear sweep
  may run per hop. Preserve earlier timer/serial/STAT/VBlank bounds and four-T
  reload/DMA/input sampling. Normal CPU, Compatible and Manual clocks stay
  unchanged. Future audio oscillators/envelopes or scanline capture must add
  event handling before using these longer waits. Compare complete state with
  one-edge CSS references and full-memory native continuation, not host traces.
