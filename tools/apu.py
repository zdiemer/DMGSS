"""DMG APU control circuitry emitted as CSS, never Python ROM execution.

This models CPU-visible power, DAC/trigger status, length and pulse-1 sweep.
Waveforms, envelopes/mixing and audible output are not implemented. Active
wave-RAM access remains an explicit unsupported bus operation until its narrow
DMG access window and corruption behavior can be modeled.

References: gbdev.io/pandocs/Audio_Registers.html and
https://gbdev.gg8.se/wiki/articles/Gameboy_sound_hardware
"""
NR52 = 0xFF26
REGISTERS = tuple(range(0xFF10, 0xFF40))
WAVE = tuple(range(0xFF30, 0xFF40))
MASKS = dict(zip(range(0xFF10, 0xFF27),
    [0x80,0x3F,0,0xFF,0xBF, 0xFF,0x3F,0,0xFF,0xBF,
     0x7F,0xFF,0x9F,0xFF,0xBF, 0xFF,0xFF,0,0,0xBF, 0,0,0x70]))
UNUSED = (0xFF15, 0xFF1F, *range(0xFF27, 0xFF30))
STORED = tuple(a for a in REGISTERS if a not in UNUSED)
CHANNELS = ((0xFF11,0xFF12,0xFF14,64), (0xFF16,0xFF17,0xFF19,64),
            (0xFF1B,0xFF1A,0xFF1E,256), (0xFF20,0xFF21,0xFF23,64))
WIDTHS = {'apu-frame':3, 'apu-length1':7, 'apu-length2':7, 'apu-length3':9,
          'apu-length4':7, 'apu-shadow':11, 'apu-sweep-timer':4,
          'apu-sweep-enabled':1, 'apu-negated':1}


def bit(value, n):
    return f'mod(round(down,({value}) / {1 << n}),2)'


def read(address, clocked=False):
    if address in UNUSED: return '255'
    if address == NR52 and clocked: return 'calc(112 + var(--apu-status-clock))'
    value=f'var(--m{address})'
    mask=MASKS.get(address,0)
    # Keep raw write latches distinct from CPU-visible read masks.
    return 'calc(' + str(mask) + ''.join(
        f' + {1 << b} * {bit(value,b)}' for b in range(8) if not mask & (1 << b)) + ')'


def circuit(equals):
    expr={}
    def put(name, value):
        expr[name]=f'calc({value})'
        return f'var(--{name})'
    def raw(a): return f'var(--m{a})'
    power=put('apu-live',bit(raw(NR52),7))
    edge=put('apu-edge',f'{power} * (round(down,(var(--timer-phase) + var(--timer-cycles)) / 8192) - round(down,var(--timer-phase) / 8192))')
    # DIV reset creates an extra edge only while DIV bit 4 is high. Its hit gate
    # has no write-data dependency, so clocked reads cannot form an RMW cycle.
    div_edge=put('apu-div-edge',f'{power} * var(--io-hit65284) * {bit("var(--timer-end)",12)}')
    tick=put('apu-tick',f'max({edge},{div_edge})')
    frame=put('apu-frame-clock',f'mod(var(--apu-frame) + {tick},8)')
    # Count even sequencer steps across the bounded HALT hop. The scheduler
    # stops at the first step 2/6, so at most one nonlinear sweep is applied.
    length_tick=put('apu-length-clock',f'round(down,(var(--apu-frame) + {tick} + 1) / 2) - round(down,(var(--apu-frame) + 1) / 2)')
    sweep_tick=put('apu-sweep-clock',f'round(down,(var(--apu-frame) + {tick} + 1) / 4) - round(down,(var(--apu-frame) + 1) / 4)')
    status={}
    current={f'm{a}':raw(a) for a in STORED}
    current['apu-frame']=frame
    for ch,(_,_,control,_) in enumerate(CHANNELS,1):
        length=put(f'apu-length{ch}-clock',f'max(0,var(--apu-length{ch}) - {length_tick} * {bit(raw(control),6)})')
        current[f'apu-length{ch}']=length
        status[ch]=put(f'apu-on{ch}-clock',f'{bit(raw(NR52),ch-1)} * (1 - min(1,{length_tick}) * {bit(raw(control),6)} * (1 - min(1,{length})))')
    pace=put('apu-sweep-pace',f'mod(round(down,{raw(0xFF10)} / 16),8)')
    shift=put('apu-sweep-shift',f'mod({raw(0xFF10)},8)')
    direction=put('apu-sweep-direction',bit(raw(0xFF10),3))
    timer=put('apu-sweep-count',f'max(0,var(--apu-sweep-timer) - {sweep_tick})')
    due=put('apu-sweep-due',f'{sweep_tick} * (1 - min(1,{timer}))')
    reload=put('apu-sweep-period',f'{pace} + 8 * (1 - min(1,{pace}))')
    current['apu-sweep-timer']=put('apu-sweep-timer-clock',f'{timer} + {due} * ({reload} - {timer})')
    calculate=put('apu-sweep-calculate',f'{due} * var(--apu-sweep-enabled) * min(1,{pace})')
    delta=put('apu-sweep-delta',f'round(down,var(--apu-shadow) / pow(2,{shift}))')
    target=put('apu-sweep-target',f'var(--apu-shadow) + (1 - 2 * {direction}) * {delta}')
    overflow=put('apu-sweep-overflow',f'max(0,min(1,{target} - 2047))')
    change=put('apu-sweep-change',f'{calculate} * min(1,{shift}) * (1 - {overflow})')
    shadow=put('apu-shadow-clock',f'var(--apu-shadow) + {change} * ({target} - var(--apu-shadow))')
    second=put('apu-sweep-second',f'{shadow} + (1 - 2 * {direction}) * round(down,{shadow} / pow(2,{shift}))')
    bad=put('apu-sweep-stop',f'max({calculate} * {overflow},{change} * max(0,min(1,{second} - 2047)))')
    status[1]=put('apu-on1-sweep',f'{status[1]} * (1 - {bad})')
    current['apu-shadow']=shadow
    current['apu-negated']=put('apu-negated-clock',f'max(var(--apu-negated),{calculate} * {direction})')
    current['apu-sweep-enabled']='var(--apu-sweep-enabled)'
    current['m65299']=put('apu-frequency-low-clock',f'{raw(0xFF13)} + {change} * (mod({shadow},256) - {raw(0xFF13)})')
    current['m65300']=put('apu-frequency-high-clock',f'{raw(0xFF14)} + {change} * (round(down,{shadow} / 256) - mod({raw(0xFF14)},8))')
    current[f'm{NR52}']=put('apu-status-clock',f'128 * {power}' + ''.join(f' + {1 << (ch-1)} * {status[ch]}' for ch in status))
    # Word stores are validated atomically by the CPU, then their two writes
    # are applied in hardware order: low/high for LD [nn],SP, high/low for stack.
    reverse=put('apu-write-reverse',f'var(--word) * (1 - ({equals("opcode",8)}))')
    for lane in (0,1):
        suffix=f'w{lane}'
        choose_second=reverse if lane==0 else f'(1 - {reverse})'
        address=put(f'apu-address-{suffix}',f'var(--bus-address) + ({choose_second}) * (var(--bus-address2) - var(--bus-address))')
        data=put(f'apu-data-{suffix}',f'var(--write) + ({choose_second}) * (var(--write2) - var(--write))')
        enabled=put(f'apu-write-{suffix}',f'var(--enabled) * var(--writing)' + (' * var(--word)' if lane else ''))
        before=current.copy()
        old_power=put(f'apu-power-{suffix}',bit(before[f'm{NR52}'],7))
        hit={a:put(f'apu-hit{a}-{suffix}',f'{enabled} * max(0,1 - abs({address} - {a}))') for a in STORED}
        new_power=put(f'apu-new-power-{suffix}',f'{old_power} + {hit[NR52]} * ({bit(data,7)} - {old_power})')
        off=put(f'apu-off-{suffix}',f'{hit[NR52]} * (1 - {bit(data,7)})')
        restart=put(f'apu-restart-{suffix}',f'{hit[NR52]} * (1 - {old_power}) * {new_power}')
        for a in STORED:
            if a == NR52: continue
            writable=hit[a] if a in WAVE else f'{hit[a]} * {old_power}'
            value=data
            # Unused bits and write-only trigger bits do not become latches.
            if a in (0xFF14,0xFF19,0xFF1E):value=f'mod({data},8) + 64 * {bit(data,6)}'
            if a == 0xFF23:value=f'64 * {bit(data,6)}'
            if a == 0xFF10:value=f'mod({data},128)'
            if a == 0xFF1A:value=f'128 * {bit(data,7)}'
            if a == 0xFF1C:value=f'32 * mod(round(down,{data} / 32),4)'
            # Length writes while off affect the DMG counter, not duty latches.
            value=f'{before[f"m{a}"]} + ({writable}) * (({value}) - {before[f"m{a}"]})'
            current[f'm{a}']=put(f'apu-r{a}-{suffix}',value if a in WAVE else f'({value}) * (1 - {off})')
        current['apu-frame']=put(f'apu-frame-{suffix}',f'{before["apu-frame"]} * (1 - max({off},{restart}))')
        active={}
        for ch,(length_reg,dac_reg,control,limit) in enumerate(CHANNELS,1):
            old_length=before[f'apu-length{ch}']
            length=put(f'apu-length{ch}-load-{suffix}',f'{old_length} + {hit[length_reg]} * ({limit} - mod({data},{limit}) - {old_length})')
            trigger=put(f'apu-trigger{ch}-{suffix}',f'{hit[control]} * {old_power} * {bit(data,7)}')
            length_on=put(f'apu-length-on{ch}-{suffix}',bit(current[f'm{control}'],6))
            extra=put(f'apu-length-extra{ch}-{suffix}',f'{hit[control]} * {old_power} * mod({before["apu-frame"]},2) * (1 - {bit(before[f"m{control}"],6)}) * {length_on}')
            length=put(f'apu-length{ch}-extra-{suffix}',f'max(0,{length} - {extra})')
            empty=put(f'apu-length-empty{ch}-{suffix}',f'1 - min(1,{length})')
            length=put(f'apu-length{ch}-{suffix}',f'{length} + {trigger} * {empty} * ({limit} - {length_on} * mod({before["apu-frame"]},2))')
            current[f'apu-length{ch}']=length
            dac=put(f'apu-dac{ch}-{suffix}',bit(current[f'm{dac_reg}'],7) if ch==3 else f'min(1,round(down,{current[f"m{dac_reg}"]} / 8))')
            active[ch]=put(f'apu-on{ch}-{suffix}',f'{new_power} * {dac} * max({trigger},{bit(before[f"m{NR52}"],ch-1)} * (1 - {extra} * {empty}))')
        # Trigger reloads the sweep shadow/timer and checks an immediate overflow.
        trigger='var(--apu-trigger1-'+suffix+')'
        frequency=put(f'apu-frequency-{suffix}',f'{current["m65299"]} + 256 * mod({current["m65300"]},8)')
        sweep=current['m65296']
        shift_new=put(f'apu-shift-{suffix}',f'mod({sweep},8)')
        dir_new=put(f'apu-direction-{suffix}',bit(sweep,3))
        pace_new=put(f'apu-pace-{suffix}',f'mod(round(down,{sweep} / 16),8)')
        trigger_target=put(f'apu-trigger-target-{suffix}',f'{frequency} + (1 - 2 * {dir_new}) * round(down,{frequency} / pow(2,{shift_new}))')
        trigger_overflow=put(f'apu-trigger-overflow-{suffix}',f'{trigger} * min(1,{shift_new}) * max(0,min(1,{trigger_target} - 2047))')
        negate_stop=put(f'apu-negate-stop-{suffix}',f'{hit[0xFF10]} * {old_power} * {before["apu-negated"]} * (1 - {dir_new})')
        active[1]=put(f'apu-on1-final-{suffix}',f'{active[1]} * (1 - max({trigger_overflow},{negate_stop}))')
        for name,value in {
            'apu-shadow':frequency,
            'apu-sweep-timer':f'{pace_new} + 8 * (1 - min(1,{pace_new}))',
            'apu-sweep-enabled':f'min(1,{pace_new} + {shift_new})',
            'apu-negated':f'min(1,{shift_new}) * {dir_new}',
        }.items():
            current[name]=put(f'{name}-{suffix}',f'({before[name]} + {trigger} * (({value}) - {before[name]})) * (1 - {off})')
        current[f'm{NR52}']=put(f'apu-status-{suffix}',f'128 * {new_power}' + ''.join(f' + {1 << (ch-1)} * {active[ch]}' for ch in active))
    step=put('apu-step','min(1,var(--timer-cycles))')
    states={name:(0,f'calc(var(--{name}) + {step} * (({value}) - var(--{name})))') for name,value in current.items()}
    return expr, states
