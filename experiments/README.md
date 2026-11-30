# Anchor-backed CPU data reads

This research fixture connects CSS anchor geometry to the existing SM83 CPU's
**two data-read lanes**. It is not selected by the converter or any deployed
execution mode. `tools/` remains unchanged.

The experiment retains the full original RAM aliases, instruction-fetch provider,
DMA provider and register/peripheral logic. Fixed-position anchors expose packed
16-bit words; later CPU stages select earlier write anchors with the same name.
A 100%-width bridge makes the selected geometry available to numeric CSS
expressions in both Chromium and WebKit. Only the selected word is read through
geometry. This is a correctness prototype, not evidence of reduced memory use.

## Reproduce

Generate inputs from the repository root, placing disposable files in scratch:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tools python3 experiments/anchor_memory.py "$WORKSPACE_SCRATCH/dmgss-anchor-probe"
```

Run the observer inside an **isolated browser container** on the test node, with
a hard memory limit. Never launch these full-map pages beside the workspace
agent. The module path defaults to the existing test container's Playwright:

```bash
PLAYWRIGHT_MODULE=/app/node_modules/playwright node experiments/anchor_memory_probe.cjs /path/to/generated/fixtures
```

Optional trailing case names select a subset. The observer verifies fixture
hashes, disables page JavaScript, drives a native checkbox and reads computed
state. It does not write CPU state. Browser restarts separate cases; each case
loads the reference and experiment sequentially in the same browser process.
The generated ROMs are original fixture programs. Python only emits their bytes
and generic CSS instruction logic; it does not execute them.

The matrix covers repeated byte writes, a two-byte write across a page boundary,
WRAM/echo wrapping, VRAM CB operations, atomic rejection, modified code executed
from RAM, switching among 32 KiB cartridge-RAM banks, and DMA executing from HRAM.
Literal expected outcomes supplement complete-state comparisons against the
unchanged provider. A test observer is not an independent hardware emulator.

## Integration boundaries

- The experimental batch has 24 stages because its extra wrappers consume DOM
  depth. Production modes retain 128 stages.
- Typed address/enable query values use `calc()` on both sides. The existing
  **unregistered** MBC RAM-enable field uses literal `1`; wrapping that query in
  `calc()` prevents its writer from matching in both engines.
- New wrappers require adapting both RAM write-slot and separately emitted DMA
  source selectors. Omitting either was caught by full-state comparisons.
- Readers and writers use fixed positioning so older word anchors remain
  eligible through nested stages. Absolute-positioned nested readers failed the
  earlier arithmetic component probe.
- Full RAM propagation and the original DMA source circuit are intentionally
  retained. Removing them requires a separate fetch/DMA/export design.
- No Automatic-bank copy, readiness handshake, rapid joypad transition, page
  transition capacity, real-device iOS or game-playability claim follows from
  these bounded comparisons. See `docs/READER_EXPERIMENTS.md` for rejected prior
  Automatic-reader approaches.

## Recorded results

The eight-case matrix passed in Chromium and WebKit: 510,888 full-state
field comparisons across three native seed selections per case, with no
script execution or runtime requests. The container peaked at
6.21 GiB under a 10 GiB limit, with no OOM events.

A separate licensed-game checkpoint comparison matched all 12,695 fields in
both engines after 24 generic stages, with 19 instructions retired and no fault.
It peaked at 2.88 GiB. That short checkpoint comparison does not establish
fresh-upload gameplay or a speed improvement. ROM bytes and snapshots are not
committed. Source and fixture hashes, counts and results are in `results.json`.

## Instruction-fetch extension

Pass `--fetch` to the generator to replace all three packed RAM instruction
fetches as well as both data lanes. Logical PC, HALT-bug suppression, echo
canonicalization and cartridge-RAM banking are applied independently to every
lane, using the previous stage's next-state latches. Retained RAM commits before
the first fetch port. ROM and I/O byte providers remain unchanged.

This adds eight original fixtures for odd-word immediates, DFFF/E000 echo wrap,
FDFF/FE00 transitions, FFFF/0000 PC wrap, HALT-bug duplicate fetch, atomic fetch
rejection, banked cartridge-RAM execution and disabled-RAM FF/RST behavior. The
observer compares opcode/immediate values and all three packed fetch lanes as
well as the earlier data-path assertions. It counts only compared stage fields.

All 16 cases passed in both engines, with 689,384 complete-state
field comparisons and 27,684 intermediate checks. Peak container memory
was 7.35 GiB under a 12 GiB cap; OOM counters stayed zero. The licensed-game
checkpoint again matched all 12,695 fields after 19 retired instructions, peaking
at 4.51 GiB. This is still a bounded correctness experiment. Its deeper wrappers
retain the 24-stage experimental limit and do not solve the production memory or
128-stage depth problem.

`fetch-results.json` pins this extension's sources and results. The earlier
`results.json` remains the historical data-only record; all 16 data-only HTML
outputs remain byte-identical after the extension.
