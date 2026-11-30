"""Bounded CSS bus queries. ROM bytes are encoded; no instructions run here."""
from collections import Counter
import re


def dependent_expressions(expressions, roots):
    # Native if(style(--key:...)) reads a property even when every result is
    # a literal. Include those edges as well as ordinary var() references.
    dependencies = {name: set(re.findall(r'(?:var|style)\(\s*--([\w-]+)', value))
                    for name, value in expressions.items()}
    selected = set(roots)
    while True:
        extended = selected | {name for name, inputs in dependencies.items() if inputs & selected}
        if extended == selected:
            return selected
        selected = extended


class PagedBus:
    """Select one physical page on an ancestor, then one word locally."""
    def __init__(self, rom, choose, memory_words, word_name, rom_queries=True):
        self.rom, self.choose = rom, choose
        self.rom_queries = rom_queries
        self.memory_words, self.word_name = memory_words, word_name
        self.expressions, self.rules, self.fetch_seeds = {}, [], []
        self.data_roots = {'read', 'read2', 'ram-bus-address-word', 'ram-bus-address2-word'}

    def physical(self, address, bank, high='var(--mbc-high)', mode='var(--mbc-mode)'):
        return self.rom.physical(address, bank, high, mode)

    def lookup(self, key, extra, valid):
        fetch = key in ('bus-pc', 'bus-pc1', 'bus-pc2')
        target = '.pipeline-read' if fetch else '.pipeline-read > .pipeline-data'
        prefix = f'paged-rom-{key}'
        physical = self.physical(f'var(--{key})', 'var(--mbc-bank)')
        self.expressions[prefix+'-slot'] = f'calc(mod(round(down,({physical}) / 2),128))'
        self.expressions[prefix+'-packed'] = str(self.rom.fill * 257)
        self.expressions[prefix+'-byte'] = f'calc(mod(round(down,var(--{prefix}-packed) / (1 + 255 * mod(var(--{key}),2))),256))'
        if fetch:
            offset = {'bus-pc':0, 'bus-pc1':1, 'bus-pc2':2}[key]
            logical = 'var(--next-pc)' if not offset else f'mod(var(--next-pc) - var(--next-halt-bug) + {offset},65536)'
            canonical = f'({logical}) - 8192 * max(0,min(1,({logical}) - 57343,65024 - ({logical})))'
            page_property = f'paged-ram-{key}-page'
            ram_address = self.rom.ram_physical(canonical, 'next-')
            self.fetch_seeds.append(f'--{page_property}:calc(round(down,({ram_address}) / 256));')
            physical_next = self.physical(canonical, 'var(--next-mbc-bank)',
                                          'var(--next-mbc-high)', 'var(--next-mbc-mode)')
            self.fetch_seeds.append(f'--{prefix}-page:calc(round(down,({physical_next}) / 256));')
        else:
            page_property = f'ram-{key}-page'
            self.expressions[prefix+'-page'] = f'calc(round(down,({physical}) / 256))'
            self.data_roots.add(prefix+'-packed')
        pages = {}
        for address in self.memory_words:
            pages.setdefault(address // 256, {})[address // 2 % 128] = f'var(--{self.word_name(address)})'
        for page, words in pages.items():
            selected = self.choose(f'ram-{key}-slot', words, 0)
            self.rules.append(f'@container style(--{page_property}:calc({page})) {{{target} {{--ram-{key}-word:{selected};}}}}')
        if not self.rom_queries:
            # Fixed single-step conformance inputs use their independent ROM
            # provider while exercising the same phased CPU and RAM bus.
            return self.rom.lookup(key, self.choose, extra, valid)
        # Reuse the packed result property for every physical page. The number
        # of global registered properties no longer grows with cartridge size.
        def at(address):
            return self.rom.data[address-self.rom.base] if self.rom.base <= address < self.rom.end else 255
        unique = {}
        for page in range(self.rom.base // 256, (self.rom.end + 255) // 256):
            pairs = tuple(at(page*256+i) + 256*at(page*256+i+1) for i in range(0,256,2))
            if all(value == self.rom.fill * 257 for value in pairs):
                continue
            unique.setdefault(pairs, []).append(page)
        for pairs, pages in unique.items():
            fill = Counter(pairs).most_common(1)[0][0]
            differences = {i:value for i,value in enumerate(pairs) if value != fill}
            selected = self.choose(prefix+'-slot', differences, fill) if differences else str(fill)
            condition = ' or '.join(f'style(--{prefix}-page:calc({page}))' for page in pages)
            self.rules.append(f'@container {condition} {{{target} {{--{prefix}-packed:{selected};}}}}')
        selected = self.choose(key, extra, f'var(--{prefix}-byte)')
        return f'calc(255 + ({valid}) * (({selected}) - 255))'

    def emit(self, expressions):
        expressions.update(self.expressions)
        for key in ('pc', 'pc1', 'pc2', 'address', 'address2'):
            expressions[f'ram-bus-{key}-word'] = '0'
        data = dependent_expressions(expressions, self.data_roots)
        # Address validity and peripheral clock reads must be available before
        # selecting data pages. A dependency regression must fail generation.
        required = {'address', 'address2', 'enabled', 'invalid', 'duration', 'hardware-if', 'writing', 'word'}
        assert not required & data, f'Data-dependent bus validation: {required & data}'
        names = set(self.expressions)
        for key in ('pc', 'pc1', 'pc2'):
            names.update((f'paged-ram-bus-{key}-page', f'paged-rom-bus-{key}-page'))
        css = '\n'.join(f'@property --{name} {{syntax:"<integer>";inherits:true;initial-value:0;}}' for name in sorted(names))
        css += '\n.clock,.auto-seed,.checkpoint-seed,.pipeline-seed,.pipeline-execute {' + ''.join(self.fetch_seeds) + '}\n'
        for selector, phase in [('.pipeline-read', set(expressions)-data), ('.pipeline-data', data)]:
            css += selector + ' {' + ''.join(f'--{name}:{value};' for name,value in expressions.items() if name in phase) + '}\n'
        return css + '\n'.join(self.rules) + '\n'
