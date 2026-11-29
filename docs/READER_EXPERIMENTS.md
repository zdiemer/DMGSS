# Automatic readback experiments

The combined-reader implementation remains the supported implementation. The
experiments below were rejected; their Chromium timings are not product gains.
They were evaluated against `fd18dc3952f6eb99d3c92f71b71bf4aab53ee411`
on 2026-11-29 with JavaScript disabled in the emulated page. Test code observed
state and used native controls; it never wrote runtime CPU or memory values.

## Why split the readers?

Inactive-bank aliases currently inherit through all 128 CPU stages even though
only output readiness and activation history need them. Moving their readback
below the final committing read reduces Chromium style work, but adds another
nested reader chain and another set of timeline consumers.

Three approaches failed broader acceptance:

| Approach | Passing evidence | Rejection |
| --- | --- | --- |
| Rebind the upper readers to the selected bank | Complete-state benchmark and RAM retention | Rapid joypad releases lost retained input/state in Chromium and WebKit, even with a complete source-readback guard. |
| Keep both timelines fixed, decode inactive values below the CPU | Joypad tests in both engines; complete-state Chromium benchmark | WebKit exhausted 6 GiB during RAM rewrites and 10 GiB while transitioning from the 8 KiB to 32 KiB cartridge case. |
| Split only the native conditional path; keep fallback readback above the CPU | Python budgets, Chromium native/forced-fallback RAM, mobile upload/reset, isolated WebKit zero-seed rewrite | WebKit still exhausted 6 GiB when a nonzero-seeded RAM page followed another page, and 10 GiB in the cartridge transition. Empty lower wrappers did not preserve the original sequence's memory behavior. |

The last variant selected its readback location with a constant container flag.
Duplicating the declarations under separate `@supports` blocks had first failed
the existing generated-document budgets; sharing them fixed size, not the
browser memory regression. Neither budget nor memory limit was raised.

## What the benchmark establishes

A diagnostic Tobu Tobu Girl checkpoint at instruction 77,184 was resumed for
1,920 instructions. Both fixed-timeline variants matched all 12,695 captured
fields of the reference at instruction 79,104. The gated variant measured
111.64 seconds of running Chromium task time versus 148.00 seconds for the
reference; total task time including pause/readback was 129.64 versus 238.01 seconds.
Its sampled container peak was 7.26 GB. These are individual isolated-container
measurements, including test observations, not a statistical throughput study.

The same gated variant passed native touch input, Automatic DMA and HALT DMA,
dense GB execution/reset, ZIP upload/reset above the old byte cap, and a
CPU-authored sprite upload/reset. Those passes do not outweigh the WebKit
failures. The original combined Streaming and 32 KiB layouts were preserved;
the transition into a large unchanged page still failed after the changed page.

## Requirements for another attempt

Keep both bank timelines fixed and source state immutable during copying.
Validate complete retained state, rapid input changes, zero/nonzero RAM and VRAM
rewrites, and consecutive page loads. Run the original cartridge 8/32 KiB
sequence as well as isolated capacity checks. A successful isolated page or
benchmark does not establish acceptable page-transition memory use. Distinguish
test-container WebKit results from real-device iOS certification.

Diagnostic game continuations are also separate from fresh-upload acceptance.
The verified implementation reached a complete checkpoint at instruction
157,952 without a CPU fault, with zero scripts and runtime requests. LCDC was
still `47` hexadecimal (LCD off); this does not establish a visible boot screen,
title screen, gameplay, or useful emulation speed.
