"""Original memory fixtures; never execute a cartridge to construct expectations."""
import json
import random
from pathlib import Path
from background import markup, stylesheet


def build(out, build_mode=None):
    out = Path(out)
    out.mkdir(parents=True,exist_ok=True)
    rng = random.Random(1949)
    vram = [rng.randrange(256) for _ in range(8192)]
    # Include every color ID in each test tile, with asymmetric rows for flips.
    vram[:16] = [0x55,0x33,0xA0,0x6F,0xF0,0xC3,0x19,0x4A,0x80,0x00,0x00,0x01,0xFF,0xFF,0x00,0x00]
    vram[32:64] = [255]*32
    cases = []
    def add(name,objects,**kwargs):
        cases.append(dict(name=name,objects=objects,**dict(lcdc=0x93,sx=253,sy=251,bgp=0x1B,obp0=0xE4,obp1=0x78,wx=7,wy=0)|kwargs))
    for tall in (False,True):
        for flags in (0,16,32,64,96,128,144,160,192,224):
            add(f'flags-{int(tall)}-{flags}',[[20,19,1,flags]],**({'lcdc':0x97} if tall else {}))
    # Ordered comparisons distinguish object-vs-object from object-vs-BG priority.
    for objects in ([[24,24,0,128],[24,24,1,0]],[[24,24,0,0],[24,24,1,128]],
                    [[24,25,0,0],[24,24,1,128]],[[24,24,0,128],[24,25,1,0]]):
        add(f'overlap-{len(cases)}',objects)
    for wx,wy in ((0,0),(7,0),(19,6),(25,12),(30,20),(166,143),(167,0),(7,144)):
        add(f'window-{wx}-{wy}',[[24,24,0,128],[24,24,1,0]],lcdc=0xF7,wx=wx,wy=wy)
    add('ten-hidden-x',[[24,0,0,0]]*10+[[24,24,1,0]])
    add('nine-hidden-x',[[24,0,0,0]]*9+[[24,24,1,0]])
    add('selection-changes-per-row',[[17+i,200,0,0] for i in range(10)]+[[24,24,1,0]],lcdc=0x97)
    add('transparent-still-selects',[[24,24,0,0]]*10+[[24,24,1,0]])
    add('all-40',[[16+(i//10)*24,8+(i%10)*16,i*5,(i%16)*16] for i in range(40)],lcdc=0xF7,wx=83,wy=37)
    add('bg-off',[[24,24,0,128]],lcdc=0x92)
    add('obj-off',[[24,24,0,0]],lcdc=0x91)
    add('lcd-off',[[24,24,0,0]],lcdc=0x13)
    add('clipping',[[1,1,0,0],[159,167,255,96],[15,8,2,64],[16,7,4,32]],lcdc=0x97)
    add('unsigned-obj-signed-bg',[[24,24,255,128],[36,23,128,16]],lcdc=0x87)
    add('last-tile-eight-high',[[24,24,255,96]],lcdc=0x93)
    values = ''.join(f'--vram{0x8000+i}:{vram[i]+256*vram[i+1]};' for i in range(0,8192,2))
    (out/'view.css').write_text(stylesheet()+'\nhtml,body{margin:0}.bg-view{width:160px;height:144px;'+values+'}')
    for n,c in enumerate(cases):
        regs = {0xFF40:c['lcdc'],0xFF42:c['sy'],0xFF43:c['sx'],0xFF47:c['bgp'],0xFF48:c['obp0'],0xFF49:c['obp1'],0xFF4A:c['wy'],0xFF4B:c['wx']}
        regs.update({0xFE00+i*4+j:value for i,obj in enumerate(c['objects']) for j,value in enumerate(obj)})
        seed = ''.join(f'--m{a}:{v};' for a,v in regs.items())
        (out/f'view-{n}.html').write_text('<!doctype html><link rel="stylesheet" href="view.css"><div style="'+seed+'">'+markup()+'</div>')
    (out/'cases.json').write_text(json.dumps(dict(vram=vram,cases=cases)))
    for n,(width,height,x,y) in enumerate([(182,163.390625,0,.21875),(185,166.5,.375,.625),(320,288,.5,.5),(289.3,260.8,.21875,.625)]):
        size=f'<style>.bg-view{{width:{width}px;height:{height}px;left:{x}px;top:{y}px}}</style>'
        seed='--m65344:151;--m65346:0;--m65347:0;--m65351:0;--m65352:228;--m65024:24;--m65025:24;--m65026:2;--m65027:0'
        (out/f'scaled-{n}.html').write_text('<!doctype html><link rel="stylesheet" href="view.css">'+size+'<div style="'+seed+'">'+markup()+'</div>')
    if build_mode:
        build_retained(out,vram,next(c for c in cases if c['name']=='all-40'),build_mode)


def build_retained(out,vram,case,build_mode):
    from background import install
    initial={f'm{0x8000+i}':v for i,v in enumerate(vram)}
    initial.update({f'm{0xFE00+4*i+j}':v for i,obj in enumerate(case['objects']) for j,v in enumerate(obj)})
    initial.update({f'm{a}':case[k] for a,k in [(0xFF40,'lcdc'),(0xFF42,'sy'),(0xFF43,'sx'),(0xFF47,'bgp'),(0xFF48,'obp0'),(0xFF49,'obp1'),(0xFF4A,'wy'),(0xFF4B,'wx')]})
    destination=Path(out)/'automatic'
    build_mode([0x76],destination,'automatic',initial)
    install(destination)


if __name__ == '__main__':
    import sys
    build(sys.argv[1])
