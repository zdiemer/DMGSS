"""Literal HALT event contracts and generic four-cycle reference pipelines.

No Python executes instructions or clocks. Expected event times are specified
independently from the scheduler, using the documented DMG peripheral periods.
The compact differential pages retain every CPU/peripheral field and OAM byte;
full-map continuation is tested separately.
"""
import json
from pathlib import Path
from cpu import machine
from lcd_fixtures import seed
from portable import storage
from rom import ROM
from work_memory import pack_initial, seed_property


def cases():
    rows = []
    def add(name, initial, cycles, expect=None, *, run=1, reference=True):
        rows.append(dict(name=name, initial={'pc':65408, 'sp':65534,
            'halted':1, 'm65408':0, **initial}, cycles=cycles,
            expect={'ticks':0, 'tcycles':0, 'fault':0, **(expect or {})},
            run=run, reference=reference))
    add('lcd-mode2', seed(control=64), 80, {'lcd-dot':80, 'm65345':195})
    add('lcd-mode3', seed(dot=100, mode=3, control=8), 152,
        {'lcd-dot':252, 'lcd-stat':1, 'm65295':226})
    add('lcd-hblank', seed(dot=300, mode=0, control=32), 156,
        {'lcd-line':1, 'lcd-dot':0, 'lcd-stat':1, 'm65295':226})
    add('vblank-entry', seed(line=143, dot=252, mode=0, control=16), 204,
        {'lcd-line':144, 'lcd-dot':0, 'm65295':227})
    add('vblank-line', seed(line=144, mode=1, control=16, signal=1), 456,
        {'lcd-line':145, 'lcd-dot':0, 'm65295':224})
    add('ly153-zero', seed(line=153, mode=1, control=64, lyc=0), 4,
        {'lcd-line':153, 'lcd-dot':4, 'm65348':0, 'm65295':226})
    add('ly153-end', seed(line=153, dot=4, mode=1, control=64, lyc=0, signal=1), 452,
        {'lcd-line':0, 'lcd-dot':0, 'm65348':0, 'm65295':224})
    add('stat-or-stays-high', seed(dot=300, mode=0, control=40, signal=1), 156,
        {'lcd-line':1, 'lcd-stat':1, 'm65295':224})
    add('stat-unlatched-seed', seed(dot=300, mode=0, control=8), 4,
        {'lcd-dot':304, 'm65295':226})
    add('unaligned-lcd', seed(dot=77, control=64), 4, {'lcd-dot':81, 'm65345':195})
    # Literal long-hop oracles, plus <=512-T differential cases that fit the
    # browser DOM limit. 456 dots/line, 154 lines/frame, VBlank starts at 144.
    # No test-side CPU or peripheral execution computes these expected states.
    add('stat-off-visible', seed(), 32768,
        {'lcd-line':71, 'lcd-dot':392, 'm65348':71, 'm65345':128,
         'm65284':128, 'div-low':0, 'clocked':1}, reference=False)
    add('stat-off-mode3-endpoint', seed(dot=100, mode=3), 32768,
        {'lcd-line':72, 'lcd-dot':36, 'm65348':72, 'm65345':130,
         'm65284':128, 'div-low':0, 'clocked':1}, reference=False)
    add('stat-off-long-vblank', seed(line=130), 6384,
        {'lcd-line':144, 'lcd-dot':0, 'm65348':144, 'm65345':129,
         'm65295':225, 'm65284':24, 'div-low':240, 'clocked':1}, reference=False)
    add('stat-off-two-lines', seed(line=142, dot=400, mode=0), 512,
        {'lcd-line':144, 'lcd-dot':0, 'm65348':144, 'm65345':129, 'm65295':225})
    add('stat-off-frame-wrap', seed(line=153, mode=1), 32768,
        {'lcd-line':70, 'lcd-dot':392, 'm65348':70, 'm65345':128,
         'm65284':128, 'div-low':0, 'clocked':1}, reference=False)
    add('stat-off-no-vblank-retrigger', seed(line=144, mode=1), 32768,
        {'lcd-line':61, 'lcd-dot':392, 'm65348':61, 'm65345':128,
         'm65284':128, 'div-low':0, 'clocked':1}, reference=False)
    add('stat-off-wrap-apu', seed(line=153, dot=400, mode=1,
        m65318=128, m65284=30, **{'apu-frame':2}), 512,
        {'lcd-line':1, 'lcd-dot':0, 'm65348':1, 'm65345':130,
         'm65295':224, 'apu-frame':3})
    add('stat-off-unaligned-vblank', seed(line=143, dot=455, mode=0), 4,
        {'lcd-line':144, 'lcd-dot':3, 'm65348':144, 'm65345':129, 'm65295':225})
    add('stat-off-vblank-apu', seed(line=143, dot=400, mode=0,
        m65318=128, m65284=31, **{'div-low':200}), 56,
        {'lcd-line':144, 'lcd-dot':0, 'm65348':144, 'm65345':129,
         'm65295':225, 'apu-frame':1})
    add('stat-off-ly153-endpoint', seed(line=152, dot=4, mode=1,
        lyc=0, m65282=255, m65281=165, **{'serial-phase':56}), 456,
        {'lcd-line':153, 'lcd-dot':4, 'm65348':0, 'm65345':133,
         'm65295':224, 'serial-phase':0, 'serial-bits':1, 'm65281':75, 'serial-tx':1})
    for select, phase, cycles in [(0,768,256),(1,0,16),(2,0,64),(3,0,256)]:
        add(f'timer-{select}', {'m65287':252+select, 'm65284':phase//256,
            'div-low':phase%256, 'm65285':23}, cycles, {'m65285':24})
    add('timer-overflow', {'m65287':253, 'm65285':255, 'm65286':42}, 16,
        {'m65285':0, 'timer-reload':1, 'm65295':224})
    add('timer-reload', {'timer-reload':1, 'm65286':42}, 4,
        {'m65285':42, 'timer-reload':0, 'm65295':228})
    add('unaligned-timer', {'m65287':253, 'div-low':13}, 4,
        {'div-low':17, 'm65285':1})
    add('serial-bit', {'m65282':255, 'm65281':165}, 512,
        {'m65281':75, 'serial-phase':0, 'serial-bits':1, 'serial-tx':1})
    add('serial-complete', {'m65282':255, 'm65281':255, 'serial-bits':7,
        'serial-tx':82}, 512, {'m65282':127, 'serial-count':1,
        'serial-log0':165, 'm65295':232})
    add('external-serial-quiescent', {'m65282':254}, 0, {'clocked':0})
    add('apu-length', {'m65318':129, 'm65298':240, 'm65300':64,
        'apu-length1':1, 'm65284':30, 'apu-frame':2}, 512,
        {'m65318':128, 'apu-length1':0, 'apu-frame':3})
    add('apu-long-idle', {'m65318':128}, 24576,
        {'m65284':96, 'div-low':0, 'apu-frame':3, 'apu-sweep-timer':8, 'clocked':1}, reference=False)
    add('apu-sweep', {'m65318':129, 'm65298':240, 'm65296':17,
        'm65299':232, 'm65300':3, 'apu-shadow':1000,
        'apu-sweep-timer':1, 'apu-sweep-enabled':1, 'apu-frame':2,
        'm65284':30}, 512, {'apu-shadow':1500, 'm65318':128, 'apu-frame':3})
    add('divider-wrap', {'m65318':128, 'm65284':255, 'div-low':252, 'apu-frame':2}, 4,
        {'m65284':0, 'div-low':0, 'apu-frame':3, 'apu-sweep-timer':8})
    # Literal sequencer schedules: next sweep is at step 2 or 6. The old
    # one-edge scheduler is also emitted as a CSS-only differential reference.
    for frame, edges, lengths, final in [(0,3,2,3),(1,2,1,3),(2,1,1,3),
            (3,4,2,7),(4,3,2,7),(5,2,1,7),(6,1,1,7),(7,4,2,3)]:
        add(f'apu-bulk-frame-{frame}', {
            'm65318':143, 'm65298':240, 'm65303':240, 'm65306':128, 'm65313':240,
            'm65300':64, 'm65305':64, 'm65310':64, 'm65315':64,
            'apu-frame':frame, 'apu-length1':1, 'apu-length2':2,
            'apu-length3':255, 'apu-length4':0, 'apu-sweep-timer':3}, edges*8192,
            {'apu-frame':final, 'apu-length1':0, 'apu-length2':2-lengths,
             'apu-length3':255-lengths, 'apu-length4':0, 'apu-sweep-timer':2,
             'm65318':132 if lengths==2 else 134})
        rows[-1]['event_reference_steps']=edges
    add('apu-bulk-sweep-overflow', {'m65318':129, 'm65298':240,
        'm65296':17, 'm65299':232, 'm65300':3, 'apu-shadow':1000,
        'apu-sweep-timer':1, 'apu-sweep-enabled':1}, 24576,
        {'apu-frame':3, 'apu-shadow':1500, 'm65299':220, 'm65300':5,
         'm65318':128, 'apu-sweep-timer':1})
    rows[-1]['event_reference_steps']=3
    add('apu-bulk-unaligned-wrap', {'m65318':128, 'm65284':255,
        'div-low':254, 'apu-frame':7, 'apu-sweep-timer':3}, 24580,
        {'m65284':96, 'div-low':2, 'apu-frame':3, 'apu-sweep-timer':2})
    rows[-1]['event_reference_steps']=4
    add('lcd-preempts-apu-bulk', seed(line=143,dot=452,mode=0,
        m65318=129,m65298=240,m65300=64,m65284=31,
        **{'div-low':252,'apu-length1':1}),4,
        {'lcd-line':144,'lcd-dot':0,'m65295':225,'apu-frame':1,
         'apu-length1':0,'m65318':128})
    add('timer-before-lcd', seed(dot=100, mode=3, m65287=253), 16,
        {'lcd-dot':116, 'm65285':1})
    add('simultaneous-requests', seed(line=143, dot=452, mode=0, control=16,
        **{'timer-reload':1, 'm65286':42, 'm65282':255, 'm65281':255,
           'serial-phase':508, 'serial-bits':7}), 4, {'m65295':239})
    add('joypad-first-sample', seed(m65280=223, **{'joypad-held':16}), 4,
        {'lcd-dot':4, 'm65295':240, 'joypad-lines':14})
    add('dma-active', seed(**{'dma-page':192, 'dma-index':0, 'm49152':165}), 4,
        {'dma-index':1, 'm65024':165, 'lcd-dot':4})
    add('dma-pending', seed(**{'dma-pending':2, 'm65350':192}), 4,
        {'dma-pending':1, 'dma-index':160})
    add('pause', seed(), 0, {'clocked':0, 'lcd-dot':0}, run=0)
    add('fault', seed(fault=1), 0, {'clocked':0, 'fault':1, 'lcd-dot':0})
    add('quiescent', {}, 0, {'clocked':0})
    # These execute exactly one normal CPU operation rather than an idle hop.
    add('pending-ime-off', seed(m65535=1, m65295=225), 4,
        {'pc':65409, 'halted':0, 'ticks':1, 'tcycles':4, 'lcd-dot':4})
    add('pending-ime-on', seed(m65535=1, m65295=225, ime=1), 20,
        {'pc':64, 'sp':65532, 'ime':0, 'halted':0, 'm65295':224,
         'ticks':0, 'tcycles':20, 'lcd-dot':20})
    rows[-1]['reference_steps'] = 1
    add('halt-instruction', seed(halted=0, m65408=0x76), 4,
        {'pc':65409, 'ticks':1, 'tcycles':4, 'halted':1, 'lcd-dot':4})
    return rows



def one_edge_timer(*args, **kwargs):
    from timer import circuit
    expr, states=circuit(*args, **kwargs)
    # Reference emits the previous scheduler, never runs a clock in Python.
    expr['halt-apu']='calc(8192 - var(--apu-live) * mod(var(--timer-phase),8192))'
    expr['halt-quantum']='calc(4 * max(1,round(up,min(var(--halt-timer),var(--halt-serial),var(--halt-apu),var(--halt-lcd),8192 - 8188 * var(--halt-sample)) / 4)))'
    return expr,states

def build(out):
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    rows=cases()
    import cpu
    original_timer=cpu.circuit
    for decoder in ('math','native'):
        for kind in ('reference','events','fast'):
            fast=kind=='fast'
            states={}
            def collect(definitions):
                states.update(definitions)
                return storage(definitions)
            try:
                if kind=='events': cpu.circuit=one_edge_timer
                css=machine(ROM([0]),collect,arithmetic=decoder=='math',
                    work_words=tuple(range(49152,49216,2)),video_words=(),
                    accelerated=False,halt_batching=kind!='reference').replace('\n.machine {','\n.pipeline-read {')
            finally:
                cpu.circuit=original_timer
            css+='\n.case{--run:0} #power:checked ~ .active{--run:1}\n'
            variant=f'{decoder}-{kind}'
            (out/f'{variant}.css').write_text(css)
            (out/'fields.json').write_text(json.dumps({k:v[0] for k,v in states.items()}))
            for row in rows:
                if not fast and (not row['reference'] or (kind=='events')!=('event_reference_steps' in row)): continue
                steps=1 if fast else row.get('event_reference_steps',row.get('reference_steps',max(1,row['cycles']//4)))
                assert steps<=128
                initial=''.join(f'--{seed_property(k)}:{v};' for k,v in pack_initial(row['initial']).items())
                pipeline='<div class="pipeline-read"><div class="pipeline-execute">'*steps
                pipeline+='<div class="pipeline-read result"></div>'+'</div></div>'*steps
                (out/f'{variant}-{row["name"]}.html').write_text(
                    '<!doctype html><meta charset="utf-8"><title>HALT event contract</title>'
                    f'<link rel="stylesheet" href="{variant}.css"><label for="power">Run</label>'
                    '<input id="power" type="checkbox">'
                    f'<section class="case{" active" if row["run"] else ""}" style="{initial}">{pipeline}</section>')
    (out/'cases.json').write_text(json.dumps(rows))


if __name__=='__main__': build(Path(__file__).resolve().parents[1]/'dist/tests/halt')


def build_full(out, build_mode, apu_idle=False):
    """Full WRAM/VRAM/8-KiB cartridge RAM, actual writes and a bank-spanning wait."""
    import automatic, cpu
    out=Path(out)
    data=bytearray(131072)
    data[0x40:0x45]=bytes([0xAF,0xE0,0x40,0x04,0xD9])
    code=[0x3E,165,0xEA,0,192]+[0]*126+[0x76,0x3E,165,0xEA,2,192,0x76]
    if apu_idle:
        # Preserve actual NR52 readback before powering down for stable HALT.
        code[-1:]=[0xF0,0x26,0xEA,4,192,0xAF,0xE0,0x26,0x76]
    data[0x100:0x100+len(code)]=bytes(code)
    rom=ROM(data,base=0,mbc1=True,ram_size=8192)
    initial=seed(line=80 if apu_idle else 142,sp=65534,ime=1,m65535=1,
                 **{'mbc-ram-enabled':1})
    if apu_idle:
        initial.update({'m65318':129,'m65298':240,'m65300':64,
                        'apu-length1':2,'apu-sweep-timer':3})
    for start,stop,prefix in [(32768,40960,'vram'),(49152,57344,'wram'),(65536,73728,'cram')]:
        initial.update({f'{prefix}{a}':(a*73+12345)%65536 for a in range(start,stop,2)})
    original=automatic.machine
    original_timer=cpu.circuit
    prefix='full-apu' if apu_idle else 'full'
    fields={}
    def baseline(*args,**kwargs):
        kwargs['halt_batching']=apu_idle
        return original(*args,**kwargs)
    def collect(definitions):
        fields.update({name:value for name,(value,_) in definitions.items()})
        return ''
    original(rom,collect)
    (out/'full-fields.json').write_text(json.dumps(list(fields)))
    try:
        build_mode(rom,out/f'{prefix}-fast',initial=initial)
        automatic.machine=baseline
        if apu_idle: cpu.circuit=one_edge_timer
        build_mode(rom,out/f'{prefix}-reference',initial=initial)
    finally:
        automatic.machine=original
        cpu.circuit=original_timer
