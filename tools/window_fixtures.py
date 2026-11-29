"""Original window inputs; expected pixels are independently decoded by tests."""
import json
from pathlib import Path
from background_fixtures import build as build_background_inputs
from background import markup
from cpu import machine
from portable import storage
from rom import ROM
from work_memory import seed_property


def cases():
    result = []
    def add(name, code, initial, expect, run=1):
        result.append(dict(name=name, initial={'pc':0xFF80, **initial,
            **{f'm{0xFF80+i}':v for i,v in enumerate(code)}}, expect=expect, run=run))
    for low in (0x4A,0x4B):
        key=f'm{0xFF00+low}'
        for value in (0,1,7,143,165,166,167,255):
            add(f'write-{low}-{value}',[0xE0,low],{'a':value},{key:value,'ticks':1,'fault':0})
            add(f'read-{low}-{value}',[0xF0,low],{key:value},{'a':value,key:value,'ticks':1,'fault':0})
        add(f'reset-{low}',[0xF0,low],{},{'a':0,key:0,'fault':0})
        add(f'inc-{low}',[0x34],{'h':255,'l':low,key:255},{key:0,'f':160,'fault':0})
        add(f'cb-{low}',[0xCB,0x36],{'h':255,'l':low,key:0xA5},{key:0x5A,'f':0,'fault':0})
        add(f'post-{low}',[0x22],{'h':255,'l':low,'a':42},{key:42,'l':low+1,'fault':0})
        add(f'paused-{low}',[0xE0,low],{'a':255,key:7},{key:7,'ticks':0},run=0)
        add(f'faulted-{low}',[0xE0,low],{'a':255,key:7,'fault':1},{key:7,'ticks':0,'fault':1})
    add('word-window',[0x08,0x4A,255],{'sp':0xA507},{'m65354':7,'m65355':165,'ticks':1,'fault':0})
    add('word-obp-window',[0x08,0x49,255],{'sp':0x071B},{'m65353':27,'m65354':7,'fault':0})
    add('push-window',[0xC5],{'sp':0xFF4C,'b':0xA5,'c':7},{'sp':0xFF4A,'m65354':7,'m65355':165,'fault':0})
    add('pop-window',[0xD1],{'sp':0xFF4A,'m65354':7,'m65355':165},{'sp':0xFF4C,'d':165,'e':7,'fault':0})
    add('word-trap',[0x08,0x4B,255],{'sp':0xA507,'m65355':42},{'pc':0xFF80,'sp':0xA507,'m65355':42,'ticks':0,'tcycles':0,'fault':1})
    add('fetch-window',[],{'pc':0xFF4A,'m65354':0x3E,'m65355':165},{'pc':0xFF4C,'a':165,'ticks':1,'fault':0})
    add('fetch-cross-obp',[],{'pc':0xFF49,'m65353':0x01,'m65354':7,'m65355':165},{'pc':0xFF4C,'b':165,'c':7,'ticks':1,'fault':0})
    add('fetch-trap',[],{'pc':0xFF4B,'m65355':0xCB},{'pc':0xFF4B,'m65355':0xCB,'ticks':0,'fault':1})
    return result


def build(root, build_mode):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    (root/'cases.json').write_text(json.dumps(cases()))
    for decoder in ('math','native'):
        css=machine(ROM([0]),storage,arithmetic=decoder=='math').replace('\n.machine {','\n.pipeline-read {')
        css+='\n.case{--run:0} #power:checked ~ .cases .active{--run:1}\n'
        rows=[]
        for c in cases():
            seed=''.join(f'--{seed_property(k)}:{v};' for k,v in c['initial'].items())
            active=' active' if c['run'] else ''
            rows.append(f'<section class="case{active}" style="{seed}"><div class="pipeline-read"><div class="pipeline-execute"><div class="pipeline-read result" id="{c["name"]}"></div></div></div></section>')
        (root/f'{decoder}.css').write_text(css)
        (root/f'{decoder}.html').write_text(f'<!doctype html><link rel="stylesheet" href="{decoder}.css"><label for="power">Run</label><input id="power" type="checkbox"><div class="cases">'+''.join(rows)+'</div>')
    # Reuse the original deterministic VRAM inputs, never rendered output.
    build_background_inputs(root/'pixels')
    views=[]
    for wx,wy in [(7,0),(23,31),(165,143),(167,0),(255,0),(7,144),(7,255),(1,7),(6,0)]:
        for lcdc in (0xB1,0xF9,0xA1,0xE9):
            views.append(dict(wx=wx,wy=wy,sx=251,sy=253,lcdc=lcdc,palette=27))
    for lcdc in (0,0x91,0xB0):
        views.append(dict(wx=7,wy=0,sx=9,sy=19,lcdc=lcdc,palette=228))
    (root/'views.json').write_text(json.dumps(views))
    for n,v in enumerate(views):
        values={65354:v['wy'],65355:v['wx'],65346:v['sy'],65347:v['sx'],65344:v['lcdc'],65351:v['palette']}
        seed=''.join(f'--m{k}:{value};' for k,value in values.items())
        (root/f'view-{n}.html').write_text('<!doctype html><link rel="stylesheet" href="pixels/view.css"><div style="'+seed+'">'+markup()+'</div>')
    # Four instructions set two different bytes. The final read/modify happens
    # after the complete 128-instruction bank, including real native copies.
    code=[0x3E,143,0xE0,0x4A,0x3E,165,0xE0,0x4B]+[0]*124
    code += [0xF0,0x4A,0x47,0xF0,0x4B,0x4F,0x3E,7,0xE0,0x4B,0xAF,0xE0,0x4A,0x76]
    for mode in ('portable','automatic','checkpoint','streaming'):
        build_mode(code,root/mode,mode,{})
