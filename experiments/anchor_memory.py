"""Research-only CPU memory reads through CSS anchor geometry.

Production generators are unchanged. Full RAM aliases and DMA providers remain
in place. --fetch also selects RAM instructions through anchor geometry; this
does not establish a memory improvement.
Run with PYTHONPATH=tools. This generator encodes bytes, never executes them.
"""
from contextlib import nullcontext
from unittest.mock import patch
import argparse
import hashlib
import json
from pathlib import Path

from cpu import machine
from paged_bus import PagedBus
from portable import storage
from rom import ROM
from work_memory import WORDS, VIDEO_WORDS, pack_initial, word_name, CART_START

STEPS = 24  # Experimental wrapper depth; production retains 128 stages.


class AnchorDataBus(PagedBus):
    def emit(self, expressions):
        # Keep the upstream dependency partition, ROM pages and fetch provider.
        # Replace only the two packed data-word providers after partitioning.
        self.rules = [r for r in self.rules if not any(
            f'--ram-bus-{key}-word:' in r for key in ('address', 'address2'))]
        css = super().emit(expressions)
        css = css.replace('.pipeline-read > .pipeline-data', '.pipeline-data')
        css += '\n.pipeline-data {' + ''.join(
            f'--ram-bus-{key}-word:var(--anchor-word-{key});'
            for key in ('address', 'address2')) + '}\n'
        return css


class AnchorFetchBus(AnchorDataBus):
    """Select each fetch lane from next-state logical PC before decoding it."""
    def lookup(self, key, extra, valid):
        selected = super().lookup(key, extra, valid)
        if key in ('bus-pc', 'bus-pc1', 'bus-pc2'):
            offset = {'bus-pc':0, 'bus-pc1':1, 'bus-pc2':2}[key]
            logical = ('var(--next-pc)' if not offset else
                       f'mod(var(--next-pc) - var(--next-halt-bug) + {offset},65536)')
            canonical = f'({logical}) - 8192 * max(0,min(1,({logical}) - 57343,65024 - ({logical})))'
            physical = self.rom.ram_physical(canonical, 'next-')
            self.fetch_seeds.append(f'--anchor-fetch-{key}-index:calc(round(down,({physical}) / 2));')
        return selected

    def emit(self, expressions):
        self.rules = [r for r in self.rules if not any(
            f'--ram-bus-{key}-word:' in r for key in ('pc', 'pc1', 'pc2'))]
        css = super().emit(expressions)
        for key in ('pc', 'pc1', 'pc2'):
            css += f'\n@property --anchor-fetch-bus-{key}-index {{syntax:"<integer>";inherits:true;initial-value:0}}'
        css += '\n.pipeline-read {' + ''.join(
            f'--ram-bus-{key}-word:var(--anchor-word-{key});'
            for key in ('pc', 'pc1', 'pc2')) + '}\n'
        return css


def geometry(words, fetch=False):
    rules = [
        '.anchor-base,.anchor-writer{position:fixed;left:0;top:0;height:1px;pointer-events:none;visibility:hidden}',
        '.anchor-port{position:fixed;left:0;top:0;height:1px;width:anchor-size(var(--anchor-lookup) inline,0px);container-type:inline-size;pointer-events:none;visibility:hidden}',
        '.anchor-bridge{width:100%;container-type:inline-size}',
        # Rendering CPU descendants is unnecessary for this observation fixture.
        # Visibility does not remove their geometry, unlike display:none.
    ]
    for key in (('pc', 'pc1', 'pc2') if fetch else ()) + ('address', 'address2'):
        is_fetch = key.startswith('pc')
        rules += [
            f'@property --anchor-word-{key} {{syntax:"<integer>";inherits:true;initial-value:0}}',
            f'.anchor-value-{key} {{--anchor-word-{key}:calc(100cqw / 1px)}}',
            f'.anchor-port-{key} {{--anchor-lookup:--missing-anchor}}',
            f'.anchor-writer-{key} {{width:calc(var(--ram-write-{"low" if key == "address" else "high"}) * 1px)}}',
        ]
        for address in words:
            index = f'anchor-fetch-bus-{key}-index' if is_fetch else f'ram-bus-{key}-index'
            query = f'style(--{index}:calc({address // 2}))'
            rules.append(f'@container {query} {{.anchor-port-{key} {{--anchor-lookup:--memory-{address}}}}}')
            if is_fetch:
                continue
            extra = ' and style(--word:calc(1))' if key == 'address2' else ''
            if address >= CART_START:
                # This existing CPU field is unregistered: compare its materialized
                # literal tokens, unlike the typed address/enable properties.
                extra += ' and style(--mbc-ram-enabled:1)'
            rules.append(f'@container style(--enabled:calc(1)) and style(--writing:calc(1)){extra} and {query} {{.anchor-writer-{key} {{anchor-name:--memory-{address}}}}}')
    return '\n'.join(rules)


def render(case, anchor, fetch=False):
    rom = ROM(case['rom'], compact=True, **case.get('rom_options', {}))
    words = (*VIDEO_WORDS, *WORDS, *rom.ram_words)
    initial = pack_initial(case.get('initial', {}))
    states = {}
    def retained(definitions):
        states.update({k: (initial.get(k, v), expr) for k, (v, expr) in definitions.items()})
        return storage(states, phased=True)
    with patch('paged_bus.PagedBus', AnchorFetchBus if fetch else AnchorDataBus) if anchor else nullcontext():
        css = machine(rom, retained, arithmetic=True, phased=True)
    if anchor:
        # Geometry ports sit between decode and execute. Retain the original
        # write-slot assignments at the new descendant execute node.
        css = css.replace('.pipeline-read > .pipeline-execute', '.pipeline-execute')
        # The DMA source-page provider is emitted separately from PagedBus.
        css = css.replace('.pipeline-read > .pipeline-data', '.pipeline-data')
        if fetch:
            # Commit retained RAM before the first fetch port. Registers still
            # read the existing next-state latches at pipeline-read.
            css = css.replace('.pipeline-execute > .pipeline-read', '.pipeline-execute > .anchor-port-pc')
    # Force identical seed changes through native input in both implementations.
    css += '\n#alternate:checked ~ .pipeline-seed {--next-a:calc(173)}\n'
    css += '\nbody{margin:0;font:16px sans-serif}label{display:block;padding:16px}input{margin:16px}.pipeline-seed{position:relative}\n'
    content = []
    if anchor:
        css += geometry(words, fetch=fetch)
        content.extend(f'<i class="anchor-base" style="anchor-name:--memory-{a};width:calc(var(--{word_name(a)}) * 1px)"></i>' for a in words)
    closing = 0
    for stage in range(STEPS):
        if anchor and fetch:
            for key in ('pc', 'pc1', 'pc2'):
                content.append(f'<div class="anchor-port anchor-port-{key}"><div class="anchor-bridge"><div class="anchor-value-{key}">')
                closing += 3
        content.append(f'<div class="pipeline-read" data-stage="{stage}">')
        closing += 1
        if anchor:
            for key in ('address', 'address2'):
                content.append(f'<div class="anchor-port anchor-port-{key}"><div class="anchor-bridge"><div class="anchor-value-{key}">')
                closing += 3
        content.append('<div class="pipeline-execute pipeline-data">')
        closing += 1
        if anchor:
            content.append('<i class="anchor-writer anchor-writer-address"></i><i class="anchor-writer anchor-writer-address2"></i>')
    if anchor and fetch:
        for key in ('pc', 'pc1', 'pc2'):
            content.append(f'<div class="anchor-port anchor-port-{key}"><div class="anchor-bridge"><div class="anchor-value-{key}">')
            closing += 3
    content.append('<div class="pipeline-read machine" id="result"></div>')
    content.append('</div>' * closing)
    return ('<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>CPU anchor research</title>'
            + '<style>' + css + '</style><input id="alternate" type="checkbox"><label for="alternate">Alternate A seed</label>'
            + '<div class="pipeline-seed">' + ''.join(content) + '</div>'), list(states)


CASES = [
    dict(name='forwarding', rom=[0x21,0,0xc1,0x77,0x34,0x7e,0x22,0x36,0x55,0x2b,0x7e,0x76], initial={'a':41}, expected={'a':42,'halted':1,'fault':0,'ticks':9,'wram49408':0x552a}),
    dict(name='word-page', rom=[0x31,0x34,0x12,0x08,0xff,0xc0,0x21,0xff,0xc0,0x2a,0x46,0x76], expected={'a':0x34,'b':0x12,'fault':0,'halted':1,'wram49406':0x3400,'wram49408':0x12}),
    dict(name='echo-wrap', rom=[0x31,0x78,0x56,0x08,0xff,0xdf,0xfa,0,0xe0,0x21,0xff,0xdf,0x34,0xfa,0xff,0xdf,0x76], expected={'a':0x79,'fault':0,'halted':1,'wram57342':0x7900,'wram49152':0x56}),
    dict(name='vram-cb', rom=[0x21,0xff,0x9f,0x36,0x81,0xcb,0x06,0x7e,0x76], expected={'a':3,'f':0x10,'vram40958':0x300,'fault':0,'halted':1}),
    dict(name='atomic-trap', rom=[0x31,0xff,0xff,0x08,0xff,0x9f,0x76], initial={'m40959':0x57}, expected={'fault':1,'pc':259,'ticks':1,'vram40958':0x5700}),
    dict(name='ram-fetch', rom=[0x21,0x01,0xc1,0x36,0x29,0xc3,0,0xc1], initial={'m49408':0x3e,'m49409':0,'m49410':0x3c,'m49411':0x76}, expected={'a':42,'fault':0,'halted':1,'wram49408':0x293e}),
]


# Original fixture bytes and literal outcomes, independently readable as SM83
# instructions. These are inputs to the CSS CPU, not evaluated execution traces.
cart_program = [0x3e,10,0xea,0,0,0x3e,1,0xea,0,0x60,0x3e,3,0xea,0,0x40,
                0x3e,0xa5,0xea,0,0xa0,0x21,0,0xa0,0x34,0x46,
                0x3e,0,0xea,0,0x40,0x3e,0x5a,0xea,0,0xa0,
                0x3e,3,0xea,0,0x40,0xfa,0,0xa0,0x76]
CASES.append(dict(name='cart-bank', rom=[0]*256 + cart_program + [0]*(32768-256-len(cart_program)),
                  rom_options={'base':0,'mbc1':True,'ram_size':32768},
                  expected={'a':0xa6,'b':0xa6,'fault':0,'halted':1,
                            'cram65536':0x5a,'cram90112':0xa6,'mbc-high':3,'mbc-mode':1}))
# Start in HRAM so DMA can run without triggering the intentionally unsupported
# ROM-bus contention trap. Compare every OAM byte and retained DMA/timer field.
dma_program = [0x3e,0xc0,0xe0,0x46,0x76]
CASES.append(dict(name='dma-retained', rom=[0x76],
                  initial={'pc':0xff80, **{f'm{0xff80+i}':v for i,v in enumerate(dma_program)},
                           **{f'm{0xc000+i}':(i*37+11)%256 for i in range(160)}},
                  expected={'fault':0,'halted':1,'m65024':11,'m65025':48}))


FETCH_CASES = [
    dict(name='fetch-odd-word', rom=[0x76], samples=[False],
         initial={'pc':0xc0ff,'m49407':0x21,'m49408':0x34,'m49409':0x12,'m49410':0x76},
         expected={'h':0x12,'l':0x34,'pc':0xc103,'ticks':2,'halted':1,'fault':0}),
    dict(name='fetch-echo-wrap', rom=[0x76], samples=[False],
         initial={'pc':0xdfff,'m57343':0x01,'m49152':0x34,'m49153':0x12,'m49154':0x76},
         expected={'b':0x12,'c':0x34,'pc':0xe003,'ticks':2,'halted':1,'fault':0}),
    dict(name='fetch-echo-oam', rom=[0x76], samples=[False],
         initial={'pc':0xfdff,'m56831':0x3e,'m65024':0x2a,'m65025':0x76},
         expected={'a':42,'pc':0xfe02,'ticks':2,'halted':1,'fault':0}),
    dict(name='fetch-pc-wrap', rom=[0x34,0x12,0x76], rom_options={'base':0}, samples=[False],
         initial={'pc':0xffff,'m65535':0x01},
         expected={'b':0x12,'c':0x34,'pc':3,'ticks':2,'halted':1,'fault':0}),
    dict(name='fetch-halt-bug', rom=[0x76], samples=[False],
         initial={'pc':0xc100,'halt-bug':1,'m49408':0x3e,'m49409':0x76},
         expected={'a':0x3e,'pc':0xc102,'ticks':2,'halted':1,'fault':0}),
    dict(name='fetch-atomic-trap', rom=[0x76], samples=[False],
         initial={'pc':0x9fff,'m40959':0x3e,'a':0x57},
         expected={'a':0x57,'pc':0x9fff,'ticks':0,'halted':0,'fault':1}),
    dict(name='fetch-cart-bank', rom=[0]*32768, samples=[False],
         rom_options={'base':0,'mbc1':True,'ram_size':32768},
         initial={'pc':0xa000,'mbc-ram-enabled':1,'mbc-high':3,'mbc-mode':1,
                  'm90112':0x3e,'m90113':0x2a,'m90114':0x76},
         expected={'a':42,'pc':0xa003,'ticks':2,'halted':1,'fault':0}),
    dict(name='fetch-cart-disabled', rom=[0]*0x38+[0x76]+[0]*(32768-0x39), samples=[False],
         rom_options={'base':0,'mbc1':True,'ram_size':8192},
         initial={'pc':0xa000,'sp':0xc100,'m65536':0x3e,'m65537':0x2a},
         expected={'a':0,'pc':0x39,'sp':0xc0fe,'wram49406':0xa001,'ticks':2,'halted':1,'fault':0}),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--fetch', action='store_true', help='Also use anchors for all three packed RAM fetch lanes')
    args = parser.parse_args()
    output = args.output; output.mkdir(parents=True, exist_ok=True)
    manifest = {'scope':'Experimental CPU data reads and write forwarding; full production RAM/fetch/DMA retained. Not Automatic storage or game acceptance.', 'steps':STEPS, 'cases':[], 'files':{}}
    if args.fetch:
        manifest['scope'] = 'Experimental CPU fetch/data reads and ordered writes; original full RAM aliases and DMA retained. Not Automatic storage or game acceptance.'
    manifest['fetch_anchors'] = args.fetch
    cases = CASES + (FETCH_CASES if args.fetch else [])
    for case in cases:
        item = {k:case[k] for k in ('name','expected')}
        if 'samples' in case:
            item['samples'] = case['samples']
        item['ram_size'] = case.get('rom_options', {}).get('ram_size',0)
        for anchor in (False, True):
            html, fields = render(case, anchor, fetch=args.fetch)
            filename = case['name'] + ('-anchor.html' if anchor else '-reference.html')
            (output/filename).write_text(html)
            item['fields'] = fields
            manifest['files'][filename] = hashlib.sha256(html.encode()).hexdigest()
        manifest['cases'].append(item)
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({'cases':len(cases), 'fields':len(fields), 'files':len(manifest['files'])}))


if __name__ == '__main__':
    main()
