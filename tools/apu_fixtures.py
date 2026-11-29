"""Original single-step APU inputs with literal hardware-contract expectations."""
import json
from pathlib import Path
from cpu import machine
from portable import storage
from rom import ROM
from work_memory import seed_property


def cases():
    rows=[]
    def add(name,code,initial,expect,run=1):
        rows.append(dict(name=name,initial={'pc':0xFF80,**initial,**{f'm{0xFF80+i}':v for i,v in enumerate(code)}},expect=expect,run=run))
    # Read mask table from gbdev's hardware measurements, independent of apu.py.
    masks=[128,63,0,255,191,255,63,0,255,191,127,255,159,255,191,255,255,0,0,191,0,0,112]+[255]*9+[0]*16
    for offset,mask in enumerate(masks):
        address=0xFF10+offset
        for value in (0,0x55,0xAA,255):
            if address==0xFF26:continue
            add(f'mask-{address}-{value}',[0xF0,address&255],{'m65318':128,f'm{address}':value},{'a':value|mask,'fault':0})
    add('off-read',[0xF0,0x26],{},{'a':112,'fault':0})
    add('status-inc',[0x34],{'h':255,'l':0x26,'m65318':129,'m65298':240},{'m65318':129,'fault':0})
    add('status-cb-power-off',[0xCB,0xBE],{'h':255,'l':0x26,'m65318':129,'m65298':240},{'m65318':0,'m65298':0,'fault':0})
    add('status-set-readonly',[0xCB,0xC6],{'h':255,'l':0x26,'m65318':128},{'m65318':128,'fault':0})
    add('power-on',[0xE0,0x26],{'a':255},{'m65318':128,'fault':0})
    add('status-readonly',[0xE0,0x26],{'a':255,'m65318':128},{'m65318':128,'fault':0})
    seed={'m65318':143,'m65298':240,'m65303':240,'m65306':128,'m65313':240,'apu-frame':6,'apu-shadow':1024,'apu-sweep-enabled':1,'apu-sweep-timer':2,'apu-negated':1,'m65316':119,'m65317':255,'m65328':165}
    seed.update({f'apu-length{i}':i for i in range(1,5)})
    add('power-off',[0xE0,0x26],{'a':0,**seed},{'m65318':0,'m65298':0,'m65303':0,'m65306':0,'m65313':0,'m65316':0,'m65317':0,'m65328':165,'apu-frame':0,'apu-shadow':0,'apu-negated':0,**{f'apu-length{i}':i for i in range(1,5)},'fault':0})
    for ch,length,dac,control,limit in [(1,0x11,0x12,0x14,64),(2,0x16,0x17,0x19,64),(3,0x1B,0x1A,0x1E,256),(4,0x20,0x21,0x23,64)]:
        channel=1<<(ch-1)
        enabled={'m65318':128,f'm{0xFF00+dac}':128 if ch==3 else 240}
        add(f'length-off-{ch}',[0xE0,length],{'a':255},{f'apu-length{ch}':1,f'm{0xFF00+length}':0,'m65318':0,'fault':0})
        add(f'ignored-off-{ch}',[0xE0,dac],{'a':255},{f'm{0xFF00+dac}':0,'m65318':0,'fault':0})
        add(f'trigger-{ch}',[0xE0,control],{'a':128,**enabled},{'m65318':128|channel,f'apu-length{ch}':limit,'fault':0})
        add(f'trigger-dac-off-{ch}',[0xE0,control],{'a':128,'m65318':128},{'m65318':128,f'apu-length{ch}':limit,'fault':0})
        add(f'dac-shutdown-{ch}',[0xE0,dac],{'a':0,**enabled,'m65318':128|channel},{'m65318':128,'fault':0})
        add(f'length-expire-{ch}',[0],{**enabled,'m65318':128|channel,f'm{0xFF00+control}':64,f'apu-length{ch}':1,'m65284':31,'div-low':252},{'m65318':128,f'apu-length{ch}':0,'apu-frame':1,'fault':0})
        add(f'length-disabled-{ch}',[0],{**enabled,'m65318':128|channel,f'apu-length{ch}':1,'m65284':31,'div-low':252},{'m65318':128|channel,f'apu-length{ch}':1,'apu-frame':1,'fault':0})
        add(f'length-extra-{ch}',[0xE0,control],{'a':64,**enabled,'m65318':128|channel,f'apu-length{ch}':1,'apu-frame':1},{'m65318':128,f'apu-length{ch}':0,'fault':0})
        add(f'trigger-extra-{ch}',[0xE0,control],{'a':192,**enabled,'apu-frame':1},{'m65318':128|channel,f'apu-length{ch}':limit-1,'fault':0})
        add(f'div-edge-{ch}',[0xE0,4],{**enabled,'m65318':128|channel,f'm{0xFF00+control}':64,f'apu-length{ch}':2,'m65284':16},{'m65318':128|channel,f'apu-length{ch}':1,'apu-frame':1,'m65284':0,'fault':0})
    add('halt-length-expiry',[0],{'halted':1,'m65318':129,'m65298':240,'m65300':64,'apu-length1':1,'m65284':31,'div-low':252},{'ticks':0,'tcycles':0,'m65318':128,'apu-length1':0,'apu-frame':1,'clocked':1,'fault':0})
    add('envelope-zero-is-not-dac-off',[0xE0,0x12],{'a':8,'m65318':129,'m65298':240},{'m65318':129,'m65298':8,'fault':0})
    add('trigger-sweep-overflow',[0xE0,0x14],{'a':135,'m65318':128,'m65298':240,'m65296':17,'m65299':255},{'m65318':128,'apu-shadow':2047,'apu-sweep-timer':1,'fault':0})
    add('sweep-second-overflow',[0],{'m65318':129,'m65298':240,'m65296':17,'m65299':0,'m65300':4,'apu-shadow':1024,'apu-sweep-timer':1,'apu-sweep-enabled':1,'apu-frame':2,'m65284':31,'div-low':252},{'m65318':128,'apu-shadow':1536,'m65299':0,'m65300':6,'apu-frame':3,'fault':0})
    add('sweep-subtract',[0],{'m65318':129,'m65298':240,'m65296':25,'m65299':0,'m65300':4,'apu-shadow':1024,'apu-sweep-timer':1,'apu-sweep-enabled':1,'apu-frame':6,'m65284':31,'div-low':252},{'m65318':129,'apu-shadow':512,'m65299':0,'m65300':2,'apu-negated':1,'fault':0})
    add('clear-used-negate',[0xE0,0x10],{'a':17,'m65318':129,'m65298':240,'m65296':25,'apu-negated':1},{'m65318':128,'fault':0})
    add('pace-zero-holds-frequency',[0],{'m65318':129,'m65298':240,'m65296':1,'apu-shadow':1024,'apu-sweep-timer':1,'apu-sweep-enabled':1,'apu-frame':2,'m65284':31,'div-low':252},{'m65318':129,'apu-shadow':1024,'apu-sweep-timer':8,'fault':0})
    add('power-word-low-first',[0x08,0x25,255],{'sp':0x80A5},{'m65317':0,'m65318':128,'fault':0})
    add('power-stack-high-first',[0xC5],{'sp':0xFF27,'b':128,'c':165},{'m65317':165,'m65318':128,'sp':0xFF25,'fault':0})
    add('power-off-word-last',[0x08,0x25,255],{'sp':0x00A5,'m65318':128},{'m65317':0,'m65318':0,'fault':0})
    add('wave-off-write',[0xE0,0x30],{'a':165},{'m65328':165,'fault':0})
    add('wave-active-read-trap',[0xF0,0x30],{'m65318':132,'m65306':128},{'pc':0xFF80,'ticks':0,'fault':1})
    add('wave-active-word-trap',[0x08,0x2F,255],{'m65318':132,'m65306':128,'sp':0xA500},{'m65328':0,'pc':0xFF80,'ticks':0,'fault':1})
    add('wave-active-fetch-trap',[],{'pc':0xFF30,'m65318':132,'m65306':128,'m65328':0},{'pc':0xFF30,'ticks':0,'fault':1})
    add('masked-fetch',[0],{'pc':0xFF13},{'pc':0x38,'sp':0xFFFE,'ticks':1,'fault':0}) # Masked FF executes RST38, not raw zero.
    for kind,run,more in [('paused',0,{}),('faulted',1,{'fault':1})]:
        add(kind,[0xE0,0x26],{'a':0,**seed,**more},{k:v for k,v in seed.items()},run=run)
    return rows


def build(root,build_mode=None):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    rows=cases();(root/'cases.json').write_text(json.dumps(rows))
    for decoder in ('math','native'):
        css=machine(ROM([0]),storage,arithmetic=decoder=='math',work_words=range(0xC000,0xC040,2),video_words=range(0x8000,0x8040,2)).replace('\n.machine {','\n.pipeline-read {')
        css+='\n.case{--run:0} #power:checked ~ .cases .active{--run:1}\n'
        markup=[]
        for c in rows:
            seed=''.join(f'--{seed_property(k)}:{v};' for k,v in c['initial'].items())
            markup.append(f'<section class="case{" active" if c["run"] else ""}" style="{seed}"><div class="pipeline-read"><div class="pipeline-execute"><div class="pipeline-read result" id="{c["name"]}"></div></div></div></section>')
        (root/f'{decoder}.css').write_text(css)
        (root/f'{decoder}.html').write_text(f'<!doctype html><link rel="stylesheet" href="{decoder}.css"><label for="power">Run</label><input id="power" type="checkbox"><div class="cases">'+''.join(markup)+'</div>')
    if build_mode:
        # Real writes fill batch one; subsequent CPU reads prove bank retention.
        code=[0x3E,128,0xE0,0x26,0x3E,240,0xE0,0x12,0x3E,128,0xE0,0x14,0x3E,165,0xE0,0x30]+[0]*120
        code += [0xF0,0x26,0x47,0xF0,0x30,0x4F,0xAF,0xE0,0x26,0x76]
        for mode in ('portable','automatic','checkpoint','streaming'):build_mode(code,root/mode,mode,{})


def build_wide(root,build_mode):
    """Exercise the ninth length bit and eleventh sweep-shadow bit in real banks."""
    root=Path(root)
    code=[0x3E,128,0xE0,0x26,0x3E,240,0xE0,0x12,0x3E,193,0xE0,0x13,
          0x3E,135,0xE0,0x14,0x3E,165,0xE0,0x30,0x3E,128,0xE0,0x1A,
          0x3E,128,0xE0,0x1E]+[0]*114+[0xF0,0x26,0x47,0x76]
    for mode in ('automatic','checkpoint'):build_mode(code,root/('wide-'+mode),mode,{})
