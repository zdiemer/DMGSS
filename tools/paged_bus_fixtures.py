"""Original paged-bus contracts: runtime writes, independent lanes and the HALT bug."""
import json
from pathlib import Path

from cpu import machine
from portable import storage
from rom import ROM
from work_memory import pack_initial, seed_property


def cases():
    result = []
    def physical(address):
        return address - 8192 if 0xE000 <= address < 0xFE00 else address
    def add(name, initial, expected, steps=2):
        result.append(dict(name=name, initial=initial, expected=expected, steps=steps))

    for pc in (0xC000, 0xC0FF, 0xE0FF, 0x8FFF, 0x9FFE):
        target = pc + 1
        add(f'patch-next-opcode-{pc:x}',
            {'pc':pc, 'a':0x76, 'h':target >> 8, 'l':target & 255,
             f'm{physical(pc)}':0x77, f'm{physical(target)}':0xD3},
            {'pc':pc+2, 'a':0x76, 'ticks':2, 'tcycles':12, 'halted':1,
             'fault':0, f'm{physical(target)}':0x76})

    for pc in (0xC0FC, 0xE0FC, 0x8FFC):
        target = pc + 4
        # LD [target],SP changes both operands of the following LD BC,d16.
        memory = dict(enumerate((0x08, target & 255, target >> 8, 0x01, 0x11, 0x22), pc))
        add(f'patch-next-immediates-{pc:x}',
            {'pc':pc, 'sp':0x1234, **{f'm{physical(a)}':v for a,v in memory.items()}},
            {'pc':pc+6, 'b':0x12, 'c':0x34, 'sp':0x1234, 'ticks':2,
             'tcycles':32, 'fault':0, f'm{physical(target)}':0x34,
             f'm{physical(target+1)}':0x12})

    for pc in (0xC0FF, 0xE0FF, 0x8FFF):
        add(f'halt-bug-immediate-{pc:x}',
            {'pc':pc, 'halt-bug':1, f'm{physical(pc)}':0x3E, f'm{physical(pc+1)}':0x99},
            {'pc':pc+1, 'a':0x3E, 'ticks':1, 'tcycles':8, 'halt-bug':0, 'fault':0}, 1)
        add(f'halt-bug-third-byte-{pc:x}',
            {'pc':pc, 'halt-bug':1, f'm{physical(pc)}':0x01, f'm{physical(pc+1)}':0x34},
            {'pc':pc+2, 'b':0x34, 'c':0x01, 'ticks':1, 'tcycles':12, 'halt-bug':0, 'fault':0}, 1)

    add('fetch-wraps-from-ie-to-rom', {'pc':65535, 'm65535':0x01},
        {'pc':2, 'b':0x12, 'c':0x34, 'ticks':1, 'tcycles':12, 'fault':0}, 1)
    for pc in (0x8FFF, 0xC1FF, 0xE1FF):
        add(f'pop-independent-pages-{pc:x}',
            {'pc':pc,'sp':0xC0FF,f'm{physical(pc)}':0xC1,'m49407':0x34,'m49408':0x12},
            {'pc':pc+1,'sp':0xC101,'b':0x12,'c':0x34,'ticks':1,'tcycles':12,'fault':0},1)
    add('word-store-crosses-echo-boundary',
        {'pc':0x8000,'sp':0xABCD,'m32768':0x08,'m32769':0xFF,'m32770':0xDF},
        {'pc':0x8003,'sp':0xABCD,'m57343':0xCD,'m49152':0xAB,'ticks':1,'tcycles':20,'fault':0},1)
    return result


def build(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out/'cases.json').write_text(json.dumps(cases()))
    for decoder in ('math', 'native'):
        css = machine(ROM([0x34,0x12], base=0), lambda definitions: storage(definitions, phased=True),
                      arithmetic=decoder=='math', accelerated=False, phased=True)
        css = css.replace('\n.machine {', '\n.pipeline-read {')
        css += '\n.case{--run:0} #power:checked ~ .cases .case{--run:1}\n'
        rows = []
        for case in cases():
            initial = ''.join(f'--{seed_property(k)}:{v};' for k,v in pack_initial(case['initial']).items())
            stages = '<div class="pipeline-read"><div class="pipeline-data"><div class="pipeline-execute">' * case['steps']
            rows.append(f'<section class="pipeline-seed case" style="{initial}">{stages}'
                        f'<div class="pipeline-read result" id="{case["name"]}"></div>'
                        + '</div></div></div>' * case['steps'] + '</section>')
        (out/f'{decoder}.css').write_text(css)
        (out/f'{decoder}.html').write_text('<!doctype html><meta charset="utf-8">'
            f'<link rel="stylesheet" href="{decoder}.css"><label for="power">Run</label>'
            '<input id="power" type="checkbox"><div class="cases">'+''.join(rows)+'</div>')
