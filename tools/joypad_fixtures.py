"""Original JOYP fixtures; fixed inputs, never a generated execution trace."""
from work_memory import seed_property
from pathlib import Path
import json
from cpu import equals
from joypad import circuit
from rom import ROM


from joypad_lab import joypad_rom as input_rom


def matrix_rom():
    code=[]
    for i,selection in enumerate((0x20,0x10,0,0x30)):
        code.extend([0x3E,selection,0xE0,0,0xF0,0,0xEA,i,0xC0])
    code.extend([0x76])
    return code


def build(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    expr,states=circuit(equals)
    names=set(expr)|{'run','fault','sleeping','invalid','enabled','writing','word','bus-address','bus-address2','write','write2','m65280','joypad-held','joypad-lines'}
    css=''.join(f'@property --{n} {{syntax:"<integer>";inherits:false;initial-value:0;}}' for n in sorted(names))
    css+=''.join(f'@property --result-{n} {{syntax:"<integer>";inherits:false;initial-value:0;}}' for n in states)
    css+='.case {'+''.join(f'--{k}:{v};' for k,v in expr.items())+''.join(f'--result-{k}:{v};' for k,(_,v) in states.items())+'}'
    cases=[]
    for held in range(256):
        for select in range(4):
            cases.append(dict(held=held,select=select,old=15,write=0,writing=0))
    for old in range(16):
        for select in range(4):
            cases.append(dict(held=149,select=select,old=old,write=0,writing=1))
    for value in range(256):
        cases.append(dict(held=149,select=3,old=15,write=value,writing=1))
    for frozen in ('pause','fault','invalid'):
        cases.append(dict(held=149,select=2,old=15,write=0,writing=1,frozen=frozen))
    html=[]
    for i,c in enumerate(cases):
        frozen=c.get('frozen')
        values={'run':int(frozen!='pause'),'fault':int(frozen=='fault'),'invalid':int(frozen=='invalid'),'enabled':int(not frozen),'sleeping':0,'writing':c['writing'],'word':0,'bus-address':65280,'bus-address2':65281,'write':c['write'],'write2':0,'m65280':192+16*c['select']+c['old'],'joypad-held':c['held'],'joypad-lines':c['old']}
        html.append(f'<div class="case" data-case="{i}" style="'+''.join(f'--{k}:{v};' for k,v in values.items())+'"></div>')
    (out/'matrix.css').write_text(css)
    (out/'matrix.html').write_text('<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="matrix.css">'+''.join(html))
    (out/'cases.json').write_text(json.dumps(cases))
    (out/'input.gb').write_bytes(input_rom())


def cpu_cases():
    result=[]
    def add(name, initial, expect, code=(0,), run=1):
        result.append(dict(name=name,initial={'pc':65408,**initial,**{f'm{65408+i}':b for i,b in enumerate(code)}},expect=expect,run=run))
    pressed={'m65280':223,'joypad-held':16,'joypad-lines':15}
    add('ldh-read',pressed,{'a':222,'m65280':222,'m65295':240,'ticks':1},[0xF0,0])
    add('c-index-read',pressed|{'c':0},{'a':222,'m65295':240},[0xF2])
    add('write-masks',{'a':255,'joypad-held':149},{'m65280':255,'m65295':224},[0xE0,0])
    add('write-selects',{'a':32,'joypad-held':149},{'m65280':234,'m65295':240},[0xE0,0])
    add('word-joyp-sb',{'sp':0xA520,'joypad-held':149},{'m65280':234,'m65281':165,'m65295':240,'tcycles':20},[0x08,0,0xFF])
    add('pop-joyp-sb',pressed|{'sp':0xFF00,'m65281':66},{'b':66,'c':222,'sp':0xFF02,'m65295':240},[0xC1])
    add('word-unused-joyp',{'sp':32,'joypad-held':149},
        {'m65280':194,'m65295':240,'ticks':1,'tcycles':20,'fault':0},[0x08,0xFF,0xFE])
    add('if-write-wins',pressed|{'a':0},{'m65295':224,'joypad-lines':14},[0xE0,0x0F])
    add('if-read-edge',pressed,{'a':240,'m65295':240},[0xF0,0x0F])
    add('if-increment-edge',pressed|{'h':255,'l':15},{'m65295':241},[0x34])
    add('held-does-not-repeat',pressed|{'m65280':222,'joypad-lines':14},{'m65295':224,'joypad-lines':14})
    add('release-does-not-request',{'m65280':222,'joypad-held':0,'joypad-lines':14},{'m65280':223,'m65295':224,'joypad-lines':15})
    add('pause-freezes',pressed,{'m65280':223,'m65295':224,'joypad-lines':15,'ticks':0},run=0)
    add('fault-freezes',pressed|{'fault':1},{'m65280':223,'m65295':224,'joypad-lines':15,'ticks':0,'fault':1})
    add('trap-freezes',pressed,{'m65280':223,'m65295':224,'joypad-lines':15,'ticks':0,'fault':1},[0xD3])
    add('halt-request-with-ie-off',pressed|{'halted':1},{'m65280':222,'m65295':240,'joypad-lines':14,'ticks':0,'halted':1})
    add('ack-before-new-edge',pressed|{'m65295':240,'m65535':16,'ime':1,'sp':65534},{'pc':96,'sp':65532,'m65295':240,'ticks':0,'tcycles':20})
    from lcd_fixtures import seed
    concurrent=seed(line=143,dot=452,mode=0,control=16,**{'timer-reload':1,'m65286':42,'m65281':255,'m65282':255,'serial-phase':508,'serial-bits':7})
    add('all-five-sources',concurrent|pressed,{'m65295':255,'m65285':42,'m65282':127,'lcd-line':144})
    return result


def build_cpu(out):
    from cpu import machine
    from portable import storage
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    (out/'cpu-cases.json').write_text(json.dumps(cpu_cases()))
    for decoder in ('math','native'):
        css=machine(ROM([0]),storage,arithmetic=decoder=='math').replace('\n.machine {','\n.pipeline-read {')
        css+='\n.case{--run:0} #power:checked ~ .cases .active{--run:1}\n'
        rows=[]
        for c in cpu_cases():
            initial=''.join(f'--{seed_property(key)}:{value};' for key,value in c['initial'].items())
            active=' active' if c['run'] else ''
            rows.append(f'<section class="case{active}" style="{initial}"><div class="pipeline-read"><div class="pipeline-execute"><div class="pipeline-read result" id="{c["name"]}"></div></div></div></section>')
        (out/f'{decoder}.css').write_text(css)
        (out/f'{decoder}.html').write_text(f'<!doctype html><meta charset="utf-8"><title>JOYP boundary contracts</title><link rel="stylesheet" href="{decoder}.css"><label for="power">Run</label><input id="power" type="checkbox"><div class="cases">'+''.join(rows)+'</div>')
