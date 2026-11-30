"""Emit DMG timer circuitry as CSS. No Python executes a timer or a ROM.

The CPU still retires atomically. Six generic M-cycle lanes advance peripherals
for its 4–24 T-cycle duration, then apply CPU writes at the final boundary.
Automatic HALT can advance to the next peripheral event. Bounded/manual modes
retain one M-cycle per stage. No ROM instruction is skipped or executed here.
"""
DIV, TIMA, TMA, TAC = range(0xFF04, 0xFF08)


def circuit(choose, equals, halt_batching=False):
    expr = {
        'timer-on': f'calc(mod(round(down,var(--m{TAC}) / 4),2))',
        'timer-period': choose('timer-select', {0:1024,1:16,2:64,3:256},1024),
        'timer-select': f'calc(mod(var(--m{TAC}),4))',
        'timer-live': 'calc(max(var(--timer-on),var(--timer-reload)))',
        'timer-idle': 'calc(var(--run,1) * (1 - var(--fault)) * var(--sleeping) * max(var(--timer-live),var(--serial-live),var(--lcd-live),var(--apu-live),var(--dma-live)))',
        'timer-quantum': '4',
        'timer-cycles': 'calc(var(--enabled) * var(--duration) + var(--timer-quantum) * var(--timer-idle))',
        'timer-phase': f'calc(256 * var(--m{DIV}) + var(--div-low))',
        'timer-t0': f'var(--m{TIMA})',
        'timer-r0': 'var(--timer-reload)',
        'timer-request0': '0', 'timer-load0': '0',
    }
    if halt_batching:
        # Inactive sources impose no bound below a complete APU frame period.
        # Intermediate TIMA increments are linear while HALTed. Stop at overflow
        # itself; the following M-cycle still performs the delayed reload/IRQ.
        # With all STAT sources off, intermediate LCD modes have no side effects
        # in this timing-only model; the next LCD event is VBlank entry.
        # Scanline rendering would need its own bound here. Pending IE&IF already
        # clears sleeping; a fresh input edge must first get its ordinary sample.
        expr.update({
            'halt-timer': 'calc(8192 + var(--timer-on) * ((256 - var(--m65285)) * var(--timer-period) - mod(var(--timer-phase),var(--timer-period)) - 8192))',
            'halt-serial': 'calc(8192 + var(--serial-live) * (512 - var(--serial-phase) - 8192))',
            'halt-apu': 'calc(8192 - var(--apu-live) * mod(var(--timer-phase),8192))',
            'halt-visible': 'calc(max(0,min(1,144 - var(--lcd-line))))',
            'halt-before80': 'calc(var(--halt-visible) * max(0,min(1,80 - var(--lcd-dot))))',
            'halt-before252': 'calc(var(--halt-visible) * max(0,min(1,252 - var(--lcd-dot))))',
            'halt-ly153': f'calc(({equals("lcd-line",153)}) * max(0,min(1,4 - var(--lcd-dot))))',
            'halt-lcd-boundary': 'calc(min(456 - var(--lcd-dot),80 - var(--lcd-dot) + 456 * (1 - var(--halt-before80)),252 - var(--lcd-dot) + 456 * (1 - var(--halt-before252)),4 - var(--lcd-dot) + 456 * (1 - var(--halt-ly153))))',
            'halt-lcd-stat': 'calc(min(1,var(--lcd-control)))',
            # Strictly NEXT entry, including when already at line 144 / dot 0.
            'halt-vblank': 'calc(70224 - mod(456 * var(--lcd-line) + var(--lcd-dot) - 65664,70224))',
            'halt-lcd': 'calc(8192 + var(--lcd-live) * (var(--halt-lcd-stat) * var(--halt-lcd-boundary) + (1 - var(--halt-lcd-stat)) * var(--halt-vblank) - 8192))',
            'halt-sample': 'calc(max(var(--timer-reload),var(--dma-live),min(1,abs(var(--joypad-current) - var(--joypad-lines))),var(--lcd-live) * abs(var(--lcd-signal-start) - var(--lcd-stat))))',
            # Round UP to the first existing M-cycle sample of the event. This
            # also preserves the prior behavior of unaligned fixture phases.
            'halt-quantum': 'calc(4 * max(1,round(up,min(var(--halt-timer),var(--halt-serial),var(--halt-apu),var(--halt-lcd),8192 - 8188 * var(--halt-sample)) / 4)))',
            'timer-quantum': 'calc(4 + var(--timer-idle) * (var(--halt-quantum) - 4))',
        })
    for i in range(1,7):
        p = i-1
        expr.update({
            f'timer-go{i}': f'calc(min(1,max(0,var(--timer-cycles) / var(--timer-quantum) - {p})))',
            f'timer-edge{i}': f'calc(var(--timer-go{i}) * var(--timer-on) * (round(down,(var(--timer-phase) + {i} * var(--timer-quantum)) / var(--timer-period)) - round(down,(var(--timer-phase) + {p} * var(--timer-quantum)) / var(--timer-period))))',
            f'timer-load{i}': f'calc(var(--timer-go{i}) * var(--timer-r{p}) + (1 - var(--timer-go{i})) * var(--timer-load{p}))',
            f'timer-t{i}': f'calc(var(--timer-go{i}) * var(--timer-r{p}) * var(--m{TMA}) + (1 - var(--timer-go{i}) * var(--timer-r{p})) * mod(var(--timer-t{p}) + var(--timer-edge{i}) * (1 - var(--timer-r{p})),256))',
            f'timer-r{i}': f'calc((1 - var(--timer-go{i})) * var(--timer-r{p}) + var(--timer-edge{i}) * (1 - var(--timer-r{p})) * ({equals(f"timer-t{p}",255)}))',
            f'timer-request{i}': f'calc(max(var(--timer-request{p}),var(--timer-go{i}) * var(--timer-r{p})))',
        })
    if halt_batching:
        # Only lane 1 executes during an idle hop. It can count multiple edges,
        # ending at or before overflow. Later lanes keep the ordinary formula:
        # they either preserve this pending reload or advance one CPU M-cycle.
        expr['timer-r1'] = 'calc((1 - var(--timer-go1)) * var(--timer-r0) + (1 - var(--timer-r0)) * max(0,min(1,var(--timer-t0) + var(--timer-edge1) - 255)))'
    for addr in (DIV,TIMA,TMA,TAC):
        expr[f'io-hit{addr}'] = f'calc(var(--enabled) * var(--writing) * (({equals("address",addr)}) + var(--word) * ({equals("address2",addr)})))'
        expr[f'io-data{addr}'] = f'calc(({equals("address",addr)}) * var(--write) + var(--word) * ({equals("address2",addr)}) * var(--write2))'
    expr.update({
        'timer-end': 'calc(mod(var(--timer-phase) + var(--timer-cycles),65536))',
        'timer-new-phase': f'calc(var(--timer-end) * (1 - var(--io-hit{DIV})))',
        'timer-new-tac': f'calc(248 + mod(var(--m{TAC}) + var(--io-hit{TAC}) * (var(--io-data{TAC}) - var(--m{TAC})),8))',
        'timer-new-select': 'calc(mod(var(--timer-new-tac),4))',
        'timer-new-period': choose('timer-new-select',{0:1024,1:16,2:64,3:256},1024),
        'timer-new-on': 'calc(mod(round(down,var(--timer-new-tac) / 4),2))',
        # DIV reset or TAC changes can turn a high input into a low input.
        'timer-glitch': 'calc(var(--timer-on) * mod(round(down,var(--timer-end) / (var(--timer-period) / 2)),2) * (1 - var(--timer-new-on) * mod(round(down,var(--timer-new-phase) / (var(--timer-new-period) / 2)),2)))',
        'timer-bump': 'calc(var(--timer-glitch) * (1 - max(var(--timer-r6),var(--timer-load6))))',
        'timer-new-tma': f'calc(var(--m{TMA}) + var(--io-hit{TMA}) * (var(--io-data{TMA}) - var(--m{TMA})))',
        'timer-write-tima': f'calc(var(--io-hit{TIMA}) * (1 - var(--timer-load6)))',
        'timer-new-tima': f'calc(var(--timer-write-tima) * var(--io-data{TIMA}) + (1 - var(--timer-write-tima)) * (var(--timer-load6) * var(--timer-new-tma) + (1 - var(--timer-load6)) * mod(var(--timer-t6) + var(--timer-bump),256)))',
        'timer-new-reload': f'calc((1 - var(--timer-write-tima)) * max(var(--timer-r6),var(--timer-bump) * ({equals("timer-t6",255)})))',
    })
    states = {
        f'm{DIV}': (0,'calc(round(down,var(--timer-new-phase) / 256))'),
        'div-low': (0,'calc(mod(var(--timer-new-phase),256))'),
        f'm{TIMA}': (0,'var(--timer-new-tima)'),
        f'm{TMA}': (0,'var(--timer-new-tma)'),
        f'm{TAC}': (248,'var(--timer-new-tac)'),
        'timer-reload': (0,'var(--timer-new-reload)'),
        'clocked': (0,'calc(max(var(--clocked),min(1,var(--timer-cycles))))'),
    }
    return expr, states
