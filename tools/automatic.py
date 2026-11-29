"""CSS scroll offsets retain state; timelines read it back into a generic CPU.

No ROM execution happens here. Re-snapping moves the inactive bank's markers
to the runtime result, then a one-pixel scroll cell commits the completed bank.
"""
from work_memory import pack_initial, seed_property
from joypad import lines
from apu import WIDTHS as APU_WIDTHS
from oam_dma import WIDTHS as DMA_WIDTHS
from cpu import RAM, NATIVE_SUPPORT, machine, tile_css
from portable import storage, READER_DEPTH_LIMIT


def modulus(name):
    if name in DMA_WIDTHS: return 2 ** DMA_WIDTHS[name]
    if name in APU_WIDTHS: return 2 ** APU_WIDTHS[name]
    if name == 'mbc-bank': return 32
    if name == 'mbc-high': return 4
    if name == 'mbc-mode': return 2
    if name == 'mbc-ram-enabled': return 2
    if name == 'joypad-lines': return 16
    if name.startswith(('wram','vram','cram')): return 65536
    if name == 'lcd-dot': return 512
    if name == 'lcd-stat': return 2
    if name == 'serial-phase': return 512
    if name == 'serial-bits': return 8
    if name == 'serial-length': return 32
    if name == 'serial-count': return 65536
    return 2 if name in ('halted', 'fault', 'ime', 'ime-delay', 'halt-bug', 'timer-reload', 'clocked') else 65536 if name in ('pc', 'sp', 'ticks', 'tcycles') else 256


def reader_word(bank, slot):
    # Reader/output elements and CPU execute elements are disjoint. Reuse the
    # CPU's non-inheriting typed write slots instead of allocating another set.
    return f'write-word-{bank}-{slot}' if slot < 128 else f'auto-word-{bank}-{slot}'


def generate(rom, initial=None, arithmetic=True):
    initial = pack_initial(initial)
    states = {}

    def collect(definitions):
        states.update(definitions)
        return storage(definitions, initialize=False, phased=True)

    css = machine(rom, collect, arithmetic=arithmetic, phased=True, halt_batching=True).replace('\n.machine {', '\n.pipeline-read {')
    css = css.replace('calc(var(--ticks) + 1)', 'calc(mod(var(--ticks) + 1, 65536))')
    defaults = {name: (initial or {}).get(name, value) for name, (value, _) in states.items()}
    # Only ordinary physical RAM is packed. I/O and peripheral bookkeeping retain
    # their individual widths and semantics; the odd last HRAM byte stays alone.
    units, fields = {}, {}
    ram = set(RAM)
    paired = {address for address in ram if address % 2 == 0 and address + 1 in ram}
    for name in states:
        if name in fields:
            continue
        address = int(name[1:]) if name.startswith('m') and name[1:].isdigit() else -1
        members = (name, f'm{address+1}') if address in paired else (name,)
        unit = f'ram{address}' if len(members) == 2 else name
        units[unit] = members
        for lane, member in enumerate(members):
            fields[member] = (unit, lane)
    persistent = {unit for unit in units if unit.startswith(('wram', 'vram', 'cram'))}
    # Offset zero means never materialized; offsets 1..65536 retain a word.
    # Once either bank materializes a word, keep both cells laid out forever.
    # Repeated display:none/restore can lose WebKit's timeline state even when
    # the CPU and the other fields successfully commit the next bank.
    widths = {unit: 65537 if unit in persistent else 65536 if len(members) == 2 else modulus(unit)
              for unit, members in units.items()}
    starts = {unit: sum(defaults[member] * 256**lane for lane, member in enumerate(members))
              for unit, members in units.items()}
    results = {unit: f'var(--{members[0]})' if len(members) == 1 else
               f'var(--{members[0]}) + 256 * var(--{members[1]})'
               for unit, members in units.items()}
    targets = {unit: (f'(1 + mod(({results[unit]}) + {65536-starts[unit]},65536)) * '
                      f'min(1,abs(({results[unit]}) - {starts[unit]}) + var(--inactive-{unit}))'
                      if unit in persistent else
                      f'mod(({results[unit]}) - {starts[unit]} + {widths[unit]},{widths[unit]})')
               for unit in units}
    # Bound reader nesting as cartridge RAM expands. Materialize decoded source and
    # inactive words through reusable local integers, then expose their values, rather than inheriting thousands of raw
    # animation values through every later reader and CPU stage.
    reader_words = 128
    while (len(units) + reader_words - 1) // reader_words > READER_DEPTH_LIMIT:
        reader_words *= 2
    batches = [list(units)[i:i+reader_words] for i in range(0,len(units),reader_words)]
    groups = [['select']] + [[f'b{bank}-{unit}' for unit in batch for bank in range(2)] for batch in batches]
    names = [name for group in groups for name in group]
    rules = [css, 'body[data-automatic] {timeline-scope:' + ','.join('--t-' + n for n in names) + ';}']
    for name in ('select', 'ready', 'enabled-copy'):
        rules.append(f'@property --{name} {{syntax:"<integer>";inherits:true;initial-value:0;}}')
    rules.append('body[data-automatic] .clock {--run:0;animation:none;} .auto-reader-0 {--select:round(var(--raw-0));} .auto-reader,.auto-seed {display:contents;}')
    for i in range(reader_words * 2):
        rules.append(f'@property --raw-{i} {{syntax:"<number>";inherits:false;initial-value:0;}}')
    for i in range(reader_words):
        for name in ([reader_word(bank,i) for bank in (0,1)] if i >= 128 else []) + [f'source-low-{i}',f'source-high-{i}']:
            rules.append(f'@property --{name} {{syntax:"<integer>";inherits:false;initial-value:0;}}')
    keyframes = set()
    rules.append('@supports (animation-timeline: --memory) and (timeline-scope: --memory) and (width:calc(1px * mod(round(down, abs(-3), 1), 2) * sign(1))) {\n@container style(--automatic-style:1) {')
    for i, group in enumerate(groups):
        animations=[]
        for slot,name in enumerate(group):
            limit=1 if name=='select' else widths[name.split('-',1)[-1]]-1
            keyframes.add((slot,limit))
            animations.append(f'read-{slot}-{limit} 1s linear both')
        rules.append(f'.auto-reader-{i} {{animation:' + ','.join(animations) + ';animation-timeline:' + ','.join('--t-' + n for n in group) + ';}')
    rules.append('body[data-automatic] .power:checked ~ .clock {--run:1;}}}')
    for slot,limit in sorted(keyframes):
        rules.append(f'@keyframes read-{slot}-{limit} {{from{{--raw-{slot}:0;}}to{{--raw-{slot}:{limit};}}}}')
    # Resolve target expressions once against CPU output before clearing RAM
    # aliases from storage descendants. Substitution happens on this parent;
    # inherited expressions have only bounded literal arithmetic, never a
    # reference back into the reset scope or retained machine state.
    capture = ''.join(f'--target-{unit}:calc({target});' for unit,target in targets.items())
    resets = ''.join(f'--{prefix}{unit}:initial;' for unit in sorted(persistent)
                     for prefix in ('', 'next-', 'seed-', 'inactive-'))
    # The scoped layout bounds Chromium's growing storage styles, but increases
    # WebKit's memory use. Keep the original layout below the same capability
    # gate as native reads; both paths retain identical scroll-bank semantics.
    rules.append('.auto-output {container-name:memory-result;}'
                 '.memory-targets,.memory-target-reset {display:contents;}')
    rules.append(f'@supports {NATIVE_SUPPORT} {{.memory-targets {{' + capture + '}'
                 '.memory-target-reset {' + resets + '}}')
    cells = ['<div class="memory-targets"><div class="memory-target-reset">']
    for name in names:
        unit = name.split('-',1)[-1]
        limit = 1 if name == 'select' else widths[unit]-1
        rules.append(f'.memory-{name} {{scroll-timeline:--t-{name} y;}} .memory-{name} .memory-pad {{height:{limit+20}px;}}')
        if name == 'select':
            target = 'var(--select) + var(--enabled-copy) * var(--ready) * (1 - 2 * var(--select))'
            bank_class = ''
        else:
            target = f'var(--target-{unit},{targets[unit]})'
            bank_class = f' memory-bank-{name[1]}'
        # Both banks use the same target. Emit its fallback expression once to
        # keep dense-ROM documents within the existing conversion budgets.
        if name == 'select' or name.startswith('b0-'):
            marker = '.memory-select .memory-mark' if name == 'select' else f'.memory-b0-{unit} .memory-mark,.memory-b1-{unit} .memory-mark'
            rules.append(f'{marker} {{top:calc(({target}) * 1px);}}')
        cells.append(f'<div class="scroll-memory memory-{name}{bank_class}" aria-hidden="true" tabindex="-1"><div class="memory-pad"><div class="memory-mark"></div></div></div>')
    cells.append('</div></div>')
    # Marker movement must never resnap the source bank, including while paused
    # or after a committed HALT/fault. The inactive bank alone copies results.
    rules.append('@container style(--select:0) {body[data-automatic] .memory-bank-0 {scroll-snap-type:none}} @container style(--select:1) {body[data-automatic] .memory-bank-1 {scroll-snap-type:none}} @container style(--enabled-copy:0) {body[data-automatic] .scroll-memory {scroll-snap-type:none}}')
    seed, differences, display = [], [], []
    for i, batch in enumerate(batches,1):
        bindings = []
        for slot,unit in enumerate(batch):
            members, value, width = units[unit], starts[unit], widths[unit]
            a,b = ((f'round(var(--raw-{slot*2+bank}))' if unit in persistent else
                    f'mod(round(var(--raw-{slot*2+bank})) + {value},{width})') for bank in range(2))
            source = f'({a}) * (1 - var(--select)) + ({b}) * var(--select)'
            inactive = f'({b}) * (1 - var(--select)) + ({a}) * var(--select)'
            if unit in persistent:
                # Keep source values numeric before they enter the CPU. Pack a
                # source-active flag above the inactive offset in its existing
                # alias, avoiding another inherited field per physical word.
                inactive += f' + 65537 * min(1,{source})'
                source = f'mod(max(0,({source}) - 1) + {value},65536)'
            source_slot, inactive_slot = reader_word(0,slot), reader_word(1,slot)
            bindings.append(f'--{source_slot}:calc({source});')
            bindings.append(f'--{inactive_slot}:calc({inactive});--inactive-{unit}:var(--{inactive_slot});')
            # Compare the complete storage encoding, including materialization.
            stored = f'mod(var(--inactive-{unit}),65537)' if unit in persistent else f'var(--inactive-{unit})'
            differences.append(f'abs(({targets[unit] if unit in persistent else results[unit]}) - ({stored}))')
            for lane,name in enumerate(members):
                source=source_slot
                if len(members)==2:
                    source=f'source-{"low" if lane==0 else "high"}-{slot}'
                    bindings.append(f'--{source}:mod(round(down,var(--{source_slot}) / {256**lane}),256);')
                bindings.append(f'--seed-{name}:var(--{source});')
                seed.append(f'--{seed_property(name)}:var(--seed-{name});')
                display.append(f'--{name}:var(--seed-{name});')
            if unit in persistent:
                # Unused cells have target zero. Avoid resolving thousands of
                # identical RAM-dependent expressions while those cells remain
                # hidden; query the CPU output before the capture/reset scope.
                condition = f'style(--{unit}:{value}) and style(--seed-{unit}:{value}) and style(--inactive-{unit}:0)'
                hidden = f'.memory-b0-{unit},.memory-b1-{unit}{{display:none}}'
                rules.append(f'@container memory-result {condition} {{{hidden}@supports {NATIVE_SUPPORT} {{.memory-targets{{--target-{unit}:0}}}}}}')
        rules.append(f'.auto-reader-{i} {{' + ''.join(bindings) + '}')
    rules.append('body[data-automatic] .auto-seed {' + ''.join(seed) + '}')
    # Commit a halted/faulted RESULT before stopping. A halted SOURCE may still
    # wake on an enabled request or advance a live peripheral / pending reload.
    pending = ' + '.join(f'mod(round(down,var(--seed-m65295) / {1<<bit}),2) * mod(round(down,var(--seed-m65535) / {1<<bit}),2)' for bit in range(5))
    pending += ' + mod(round(down,var(--seed-m65287) / 4),2) + var(--seed-timer-reload) + round(down,var(--seed-m65282) / 128) * mod(var(--seed-m65282),2) + round(down,var(--seed-m65344) / 128)'
    pending += ' + round(down,var(--seed-m65318) / 128) + max(0,160 - var(--seed-dma-index)) + var(--seed-dma-pending)'
    pending += ' + abs(var(--seed-joypad-held) - var(--joypad-requested,0)) + abs(var(--seed-joypad-lines) - (' + lines('mod(round(down,var(--seed-m65280) / 16),4)', 'var(--seed-joypad-held)') + '))'
    # Materialize complete-bank comparisons in bounded groups. The output is
    # disjoint from the source readers, so their non-inheriting integer slots
    # can be reused without registering another property per RAM word/group.
    comparisons = [differences[i:i+128] for i in range(0,len(differences),128)]
    slots = [reader_word(bank,i) for bank in (0,1) for i in range(reader_words)]
    assert len(comparisons) <= len(slots)
    # A complete group is one; the slots' zero initial values fail closed if a
    # browser rejects a calculation. Never treat an invalid partial as ready.
    partials = ''.join(f'--{slots[i]}:calc(1 - min(1,' + ' + '.join(group) + '));'
                       for i,group in enumerate(comparisons))
    complete = ' + '.join(f'var(--{slots[i]})' for i in range(len(comparisons)))
    rules.append('.auto-output {' + partials + '--enabled-copy:calc(var(--run) * (1 - max(var(--seed-halted) * (1 - min(1,' + pending + ')), var(--seed-fault))));' +
                 f'--ready:calc(1 - min(1, {len(comparisons)} - (' + complete + ')));}')
    rules.append('body[data-automatic] .machine {' + ''.join(display) + '}')
    return '\n'.join(rules) + tile_css(arithmetic=arithmetic), ''.join(cells), len(groups)
