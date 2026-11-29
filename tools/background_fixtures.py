"""Original memory inputs and CPU contracts for the background view."""
from work_memory import seed_property
import json
from pathlib import Path
from background import markup, stylesheet
from cpu import machine
from portable import storage
from rom import ROM

VIEWS = [(0,0,145,228),(7,3,145,228),(255,255,145,228),(9,129,153,27),
         (255,7,137,228),(0,0,129,228),(13,25,145,0),(13,25,145,255),
         (0,0,0,228),(0,0,144,228)]


def cases():
    result=[]
    def add(name,code,initial,expect):
        result.append(dict(name=name,initial={'pc':65408,**initial,
            **{f'm{65408+i}':b for i,b in enumerate(code)}},expect=expect))
    for address in (0xFF42,0xFF43):
        name=f'm{address}';low=address&255
        add(f'reset-{low}',[0xF0,low],{}, {'a':0,name:0,'ticks':1,'fault':0})
        add(f'ldh-write-{low}',[0xE0,low],{'a':255},{name:255,'ticks':1,'fault':0})
        add(f'ldh-read-{low}',[0xF0,low],{name:165},{'a':165,'tcycles':12,'fault':0})
        add(f'c-write-{low}',[0xE2],{'a':90,'c':low},{name:90,'fault':0})
        add(f'absolute-read-{low}',[0xFA,low,255],{name:126},{'a':126,'fault':0})
        add(f'inc-{low}',[0x34],{'h':255,'l':low,name:255},{name:0,'f':160,'fault':0})
        add(f'post-{low}',[0x22],{'h':255,'l':low,'a':17},{name:17,'l':low+1,'fault':0})
        add(f'bit-{low}',[0xCB,0x46],{'h':255,'l':low,name:254},{name:254,'f':160,'fault':0})
    add('word-scroll',[0x08,0x42,255],{'sp':0xABCD},{'m65346':205,'m65347':171,'ticks':1,'fault':0})
    add('word-scy-stat',[0x08,0x41,255],{'sp':0xFF78},{'m65345':252,'m65346':255,'fault':0})
    add('word-scx-ly',[0x08,0x43,255],{'sp':0x1234},{'m65347':52,'m65348':0,'fault':0})
    add('fetch-scroll',[0],{'pc':0xFF42,'m65346':0x3E,'m65347':165},{'a':165,'pc':0xFF44,'ticks':1,'fault':0})
    return result


def build(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    (out/'cases.json').write_text(json.dumps(cases()))
    for decoder in ('math','native'):
        css=machine(ROM([0]),storage,arithmetic=decoder=='math').replace('\n.machine {','\n.pipeline-read {')
        css+='\n.case{--run:0} #power:checked ~ .cases .case{--run:1}\n'
        rows=[]
        for case in cases():
            seed=''.join(f'--{seed_property(k)}:{v};' for k,v in case['initial'].items())
            rows.append(f'<section class="case" style="{seed}"><div class="pipeline-read"><div class="pipeline-execute"><div class="pipeline-read result" id="{case["name"]}"></div></div></div></section>')
        (out/f'{decoder}.css').write_text(css)
        (out/f'{decoder}.html').write_text(f'<!doctype html><link rel="stylesheet" href="{decoder}.css"><label for="power">Run</label><input id="power" type="checkbox"><div class="cases">'+''.join(rows)+'</div>')
    # These are memory initializers, not emulated results. The test independently
    # reads tile IDs/bitplanes and checks every output pixel against Pan Docs.
    values={}
    for tile in range(384):
        for row in range(8):
            lo=((tile*7+row*19)^0xA5^((tile>>8)*101))&255
            hi=((tile*13+row*29)^0x3C^((tile>>8)*43))&255
            values[0x8000+tile*16+row*2]=lo+256*hi
    for bank in range(2):
        for i in range(1024):
            address=0x9800+bank*1024+i
            byte=(i*37+bank*61+(i//32)*17)&255
            values[address&~1]=values.get(address&~1,0)+(byte<<(8*(address%2)))
    css=stylesheet()+'\nhtml,body{margin:0}.bg-view{width:160px;height:144px;'+''.join(f'--vram{a}:{v};' for a,v in values.items())+'}'
    (out/'view.css').write_text(css)
    (out/'views.json').write_text(json.dumps(VIEWS))
    for n,(sx,sy,lcdc,palette) in enumerate(VIEWS):
        seed=f'--m65344:{lcdc};--m65346:{sy};--m65347:{sx};--m65351:{palette}'
        (out/f'view-{n}.html').write_text('<!doctype html><link rel="stylesheet" href="view.css"><div style="'+seed+'">'+markup()+'</div>')

    # Fractional page origins exposed gaps when tile height was independently
    # rounded. Every color ID maps to shade 3, so any light seam is incorrect.
    scales=[(182,163.390625,0,.21875),(185,166.5,.375,.625),
            (320,288,.5,.5),(289.3,260.8,.21875,.625)]
    for n,(width,height,x,y) in enumerate(scales):
        size=f'<style>.bg-view{{width:{width}px;height:{height}px;left:{x}px;top:{y}px}}</style>'
        seed='--m65344:145;--m65346:251;--m65347:253;--m65351:255'
        (out/f'scaled-{n}.html').write_text('<!doctype html><link rel="stylesheet" href="view.css">'+size+'<div style="'+seed+'">'+markup()+'</div>')
