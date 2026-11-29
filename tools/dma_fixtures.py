"""Original DMA hardware contracts; literal expectations, executed only by CSS."""
import json
from pathlib import Path
from cpu import machine
from portable import storage
from rom import ROM
from work_memory import pack_initial,seed_property


def cases():
    rows=[]
    def add(name,code,initial,expect,run=1):
        seed={'pc':0xFF80,**{f'm{0xFF80+i}':v for i,v in enumerate(code)},**initial}
        rows.append(dict(name=name,initial=pack_initial(seed),expect=expect,run=run))
    active={'dma-page':192,'dma-index':0,'m49152':0x65,'m49153':0xA7,'m49154':0x39,'m49155':0xD2}
    add('write-start',[0xE0,0x46],{'a':192},{'m65350':192,'dma-pending':2,'dma-index':160,'m65024':0,'fault':0})
    add('startup-idle',[0],{'m65350':192,'dma-pending':2,'m49152':101},{'dma-pending':1,'dma-index':160,'m65024':0,'fault':0})
    add('startup-copy',[0],{'m65350':192,'dma-pending':1,'m49152':101},{'dma-pending':0,'dma-page':192,'dma-index':1,'m65024':101,'fault':0})
    add('copy-first',[0],active,{'dma-index':1,'m65024':101,'m65025':0,'fault':0})
    add('copy-two',[0x3E,42],active,{'dma-index':2,'m65024':101,'m65025':167,'m65026':0,'a':42,'fault':0})
    add('copy-last',[0],{'dma-page':192,'dma-index':159,'m49311':217},{'dma-index':160,'m65183':217,'fault':0})
    add('complete-idle',[0],{'dma-page':192,'dma-index':160,'m49311':217,'m65183':44},{'dma-index':160,'m65183':44,'fault':0})
    add('restart-old-cycle',[0],{**active,'dma-index':1,'dma-pending':2,'m65350':128,'m32768':99},{'dma-pending':1,'dma-index':2,'dma-page':192,'m65025':167,'m65024':0,'fault':0})
    add('restart-new-cycle',[0],{**active,'dma-index':99,'dma-pending':1,'m65350':128,'m32768':99},{'dma-pending':0,'dma-index':1,'dma-page':128,'m65024':99,'m65123':0,'fault':0})
    add('restart-in-operation',[0x3E,42],{**active,'dma-index':1,'dma-pending':2,'m65350':128,'m32768':99},{'dma-pending':0,'dma-index':1,'dma-page':128,'m65024':99,'m65025':167,'fault':0})
    add('blocked-oam-read',[0xFA,0,0xFE],active,{'a':255,'dma-index':4,'m65024':101,'m65027':210,'fault':0})
    add('last-cycle-blocked',[0xFA,0,0xFE],{**active,'dma-index':156,'m65024':77},{'a':255,'dma-index':160,'fault':0})
    add('after-last-readable',[0xFA,0,0xFE],{**active,'dma-index':157,'m65024':77},{'a':77,'dma-index':160,'fault':0})
    add('read-last-updated',[0xFA,0x9F,0xFE],{'dma-page':192,'dma-index':159,'m49311':217,'m65183':44},{'a':217,'dma-index':160,'m65183':217,'fault':0})
    add('blocked-oam-write',[0xEA,0,0xFE],{**active,'a':55},{'m65024':101,'dma-index':4,'fault':0})
    add('last-cycle-write-ignored',[0xEA,0,0xFE],{**active,'dma-index':156,'a':55,'m65024':77},{'m65024':77,'dma-index':160,'fault':0})
    add('after-last-writable',[0xEA,0,0xFE],{**active,'dma-index':157,'a':55,'m65024':77},{'m65024':55,'dma-index':160,'fault':0})
    add('rmw-crosses-end',[0x34],{'h':254,'l':0,'dma-page':192,'dma-index':158,'m65024':77},{'m65024':0,'f':160,'dma-index':160,'fault':0})
    add('dma-register-read',[0xF0,0x46],{**active,'m65350':192},{'a':192,'dma-index':3,'fault':0})
    add('restart-write',[0xE0,0x46],{**active,'a':128},{'m65350':128,'dma-pending':2,'dma-index':3,'dma-page':192,'m65026':57,'fault':0})
    add('blocked-rom-fetch',[0],{**active,'pc':256},{'ticks':0,'pc':256,'dma-index':0,'m65024':0,'fault':1})
    add('blocked-work-read',[0xFA,0,192],active,{'ticks':0,'pc':0xFF80,'dma-index':0,'m65024':0,'fault':1})
    add('blocked-word-atomic',[0x08,0xFE,255],{**active,'sp':0xAA55,'m65534':7,'m65535':9},{'ticks':0,'pc':0xFF80,'m65534':7,'m65535':9,'dma-index':0,'fault':1})
    for name,run,more in [('paused',0,{}),('fault',1,{'fault':1}),('halt-idle',1,{'halted':1})]:
        add(name,[0],{**active,**more},{'dma-index':1 if name=='halt-idle' else 0,'m65024':101 if name=='halt-idle' else 0,'ticks':0},run)
    for source,physical in [(128,0x8000),(192,0xC000),(224,0xC000),(254,0xDE00),(255,0xDF00)]:
        add(f'source-{source}',[0],{'dma-page':source,'dma-index':0,f'm{physical}':source},{'m65024':source,'dma-index':1,'fault':0})
    for word in (0xFFFFFFFF,0xFFFFFFFE,0xFEFFFFFF,0x80000001,0x12345678):
        values=[(word>>(8*i))&255 for i in range(4)]
        add(f'number-{word:08x}',[0xC3,0x80,255],{'dma-page':192,'dma-index':0,**{f'm{49152+i}':v for i,v in enumerate(values)}},{'dma-index':4,'fault':0,**{f'm{65024+i}':v for i,v in enumerate(values)}})
    return rows


def build(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    rows=cases();(root/'cases.json').write_text(json.dumps(rows))
    for decoder,phased in [('math',False),('native',False),('phased',True)]:
        words=(*range(0xC000,0xC0A0,2),*range(0xDE00,0xDEA0,2),*range(0xDF00,0xDFA0,2))
        css=machine(ROM([0]),storage,arithmetic=decoder!='native',work_words=words,video_words=range(0x8000,0x80A0,2),phased=phased).replace('\n.machine {','\n.pipeline-read {')
        css+='\n.case{--run:0} #power:checked ~ .cases .active{--run:1}\n'
        markup=[]
        for c in rows:
            seed=''.join(f'--{seed_property(k)}:{v};' for k,v in c['initial'].items())
            markup.append(f'<section class="case{" active" if c["run"] else ""}" style="{seed}"><div class="pipeline-read"><div class="pipeline-execute{" pipeline-data" if phased else ""}"><div class="pipeline-read result" id="{c["name"]}"></div></div></div></section>')
        (root/f'{decoder}.css').write_text(css)
        (root/f'{decoder}.html').write_text(f'<!doctype html><link rel="stylesheet" href="{decoder}.css"><label for="power">Run</label><input id="power" type="checkbox"><div class="cases">'+''.join(markup)+'</div>')


def build_mapped(root):
    """2 MiB MBC1 + 32 KiB SRAM: source selection separate from CPU fetch."""
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    rom=ROM(b''.join(bytes([bank])*16384 for bank in range(128)),base=0,mbc1=True,ram_size=32768)
    rows=[]
    for name,page,low,high,mode,value in [
        ('fixed',0,1,3,0,0),('fixed-high',0,1,2,1,64),
        ('switch-zero',64,0,0,0,1),('switch-high',64,3,2,0,67),
        ('last-rom-page',127,31,3,1,127)]:
        rows.append(dict(name=name,initial={'dma-page':page,'dma-index':0,'mbc-bank':low,'mbc-high':high,'mbc-mode':mode},expect={'m65024':value,'dma-index':1,'fault':0}))
    for high,mode,enabled,value in [(0,1,1,31),(1,1,1,63),(2,1,1,95),(3,1,1,127),(3,0,1,31),(3,1,0,255)]:
        initial={'dma-page':160,'dma-index':0,'mbc-high':high,'mbc-mode':mode,'mbc-ram-enabled':enabled,**{f'm{65536+i*8192}':31+i*32 for i in range(4)}}
        rows.append(dict(name=f'cart-{high}-{mode}-{enabled}',initial=initial,expect={'m65024':value,'dma-index':1,'fault':0}))
    rows.append(dict(name='last-cart-page',initial={'dma-page':191,'dma-index':159,'mbc-high':3,'mbc-mode':1,'mbc-ram-enabled':1,'m98207':219},expect={'m65183':219,'dma-index':160,'fault':0}))
    css=machine(rom,storage,arithmetic=True,work_words=(),video_words=(),phased=True)
    css+='\n.case{--run:0} #power:checked ~ .cases .case{--run:1}\n'
    markup=[]
    for c in rows:
        c['initial']=pack_initial({'pc':0xFF80,'m65408':0,**c['initial']})
        seed=''.join(f'--{seed_property(k)}:{v};' for k,v in c['initial'].items())
        markup.append(f'<section class="case" style="{seed}"><div class="pipeline-read"><div class="pipeline-execute pipeline-data"><div class="pipeline-read result" id="{c["name"]}"></div></div></div></section>')
    (root/'mapped.css').write_text(css)
    (root/'mapped.html').write_text('<!doctype html><link rel="stylesheet" href="mapped.css"><label for="power">Run</label><input id="power" type="checkbox"><div class="cases">'+''.join(markup)+'</div>')
    (root/'mapped.json').write_text(json.dumps(rows))


def build_retention(root,build_mode):
    root=Path(root)
    # Actual CPU writes start DMA near the first bank boundary. The source
    # pattern is fixture initialization; byte zero is rewritten by the CPU.
    code=[0x3E,90,0xEA,0,192]+[0]*120+[0xC3,0x80,255]
    hram=[0x3E,192,0xE0,0x46,0x06,40,0x05,0x20,0xFD,0x76]
    initial={**{f'm{0xC000+i}':i^165 for i in range(160)},**{f'm{0xFF80+i}':v for i,v in enumerate(hram)}}
    for mode in ('portable','automatic','checkpoint','streaming'):
        build_mode(code,root/mode,mode,initial)
    for mode in ('automatic','checkpoint'):
        build_mode([0],root/('halt-'+mode),mode,{'halted':1,'dma-page':192,'dma-index':0,'m49152':170,'m49311':85})
