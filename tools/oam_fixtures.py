"""Original OAM bus/retention inputs; Python never executes the instructions."""
import json
from pathlib import Path
from cpu import machine
from portable import storage
from rom import ROM
from work_memory import pack_initial, seed_property


def cases():
    result=[]
    def add(name,code,initial,expected,run=1):
        result.append(dict(name=name,initial={'pc':0xFF80,**initial,
            **{f'm{0xFF80+i}':b for i,b in enumerate(code)}},expected=expected,run=run))
    for address in (0xFE00,0xFE01,0xFE7F,0xFE9E,0xFE9F,0xFF48,0xFF49):
        add(f'read-{address:x}',[0xFA,address&255,address>>8],{f'm{address}':165},
            {'a':165,'ticks':1,'fault':0,f'm{address}':165})
    for address in (0xFDFF,0xFE00,0xFE01,0xFE9E,0xFF47,0xFF48):
        low=address-8192 if address==0xFDFF else address
        add(f'word-{address:x}',[0x08,address&255,address>>8],{'sp':0x1234,f'm{low}':255,f'm{address+1}':255},
            {f'm{low}':52,f'm{address+1}':18,'ticks':1,'fault':0})
    add('cb-last-byte',[0xCB,0x36],{'h':0xFE,'l':0x9F,'m65183':18},
        {'m65183':33,'f':0,'ticks':1,'fault':0})
    add('increment-past-oam',[0x2A],{'h':0xFE,'l':0x9F,'m65183':90},
        {'a':90,'h':0xFE,'l':0xA0,'ticks':1,'fault':0})
    add('push-last-pair',[0xC5],{'sp':0xFEA0,'b':0xAB,'c':0xCD},
        {'sp':0xFE9E,'m65182':0xCD,'m65183':0xAB,'ticks':1,'fault':0})
    add('word-into-unused',[0x08,0x9F,0xFE],{'sp':0x1234,'m65183':165},
        {'pc':0xFF83,'sp':0x1234,'m65183':0x34,'ticks':1,'tcycles':20,'fault':0})
    add('push-across-unused',[0xC5],{'sp':0xFEA1,'b':0x12,'c':0x34,'m65183':165},
        {'sp':0xFE9F,'m65183':0x34,'ticks':1,'fault':0})
    add('fetch-last-byte',[],{'pc':0xFE9F,'m65183':0x76},
        {'pc':0xFEA0,'halted':1,'ticks':1,'fault':0})
    add('fetch-prefix-into-unused',[],{'pc':0xFE9F,'m65183':0xCB},
        {'pc':0xFEA1,'b':0,'f':128,'ticks':1,'fault':0})
    for address in (0xFEA0,0xFEFF):
        add(f'fetch-unused-{address:x}',[],{'pc':address},
            {'pc':address+1,'ticks':1,'tcycles':4,'fault':0})
    add('fetch-immediate-into-unused',[],{'pc':0xFE9F,'m65183':0x06,'b':42},
        {'pc':0xFEA1,'b':0,'ticks':1,'tcycles':8,'fault':0})
    add('fetch-upper-into-unused',[],{'pc':0xFE9E,'m65182':0x01,'m65183':0x34},
        {'pc':0xFEA1,'b':0,'c':0x34,'ticks':1,'tcycles':12,'fault':0})
    add('oam-is-not-echo',[0xEA,0,0xFE],{'a':90,'m56832':165},
        {'m56832':165,'m65024':90,'ticks':1,'fault':0})
    for name,seed,run in [('pause',{},0),('fault',{'fault':1},1)]:
        add(name,[0xEA,0x9F,0xFE],{'a':90,'m65183':165,**seed},
            {'m65183':165,'ticks':0},run)
    return result


def retained_input():
    initial={f'm{0xFE00+i}':(i*37+11)&255 for i in range(160)}
    code=[0x3E,1,0xEA,0,0xFE,0x3E,2,0xEA,0x9F,0xFE,0x31,0x12,0x34,0x08,0x48,0xFF]
    code += [0]*122+[0xFA,0x9F,0xFE,0x47,0xFA,0,0xFE,0x4F,0x76]
    return code,initial


def build(out,build_mode):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    (out/'cases.json').write_text(json.dumps(cases()))
    for decoder in ('math','native'):
        css=machine(ROM([0]),storage,arithmetic=decoder=='math',accelerated=False).replace('\n.machine {','\n.pipeline-read {')
        css+='\n.case{--run:0} #power:checked ~ .cases .active{--run:1}\n'
        rows=[]
        for case in cases():
            initial=''.join(f'--{seed_property(k)}:{v};' for k,v in pack_initial(case['initial']).items())
            active=' active' if case['run'] else ''
            rows.append(f'<section class="case{active}" style="{initial}"><div class="pipeline-read"><div class="pipeline-execute"><div class="pipeline-read result" id="{case["name"]}"></div></div></div></section>')
        (out/f'{decoder}.css').write_text(css)
        (out/f'{decoder}.html').write_text(f'<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="{decoder}.css"><label for="power">Run</label><input id="power" type="checkbox"><div class="cases">'+''.join(rows)+'</div>')
    code,initial=retained_input()
    for mode in ('portable','automatic','checkpoint','streaming'):
        build_mode(code,out/mode,mode,initial)
