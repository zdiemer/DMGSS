"""DMG OAM DMA circuits and source-page wiring; never execute ROM instructions.

FF46 writes schedule a transfer. The next M-cycle keeps the previous transfer;
then 160 consecutive M-cycles copy bytes. CPU instructions remain atomic at the
existing boundary. Non-HRAM bus conflicts other than OAM and FF46 trap explicitly.
"""
from collections import defaultdict
from work_memory import word_name

DMA = 0xFF46
SOURCE_WORDS = 40  # Four bytes per bounded, non-inheriting expression slot.
ROM_PAGE_SPACE = 131072
WIDTHS = {'dma-page': 8, 'dma-index': 8, 'dma-pending': 2}


def clamp(expr):
    return f'max(0,min(1,{expr}))'


def busy(offset):
    """Bus occupied in this M-cycle, independent of CPU acceptance/write data."""
    restart = f'min(1,var(--dma-pending)) * {clamp(f"({offset}) - var(--dma-pending) + 1")}'
    old = f'{clamp("160 - var(--dma-index)")} * {clamp(f"161 - var(--dma-index) - ({offset})")}'
    return f'max(({restart}), (1 - ({restart})) * ({old}))'


def permitted(key):
    # OAM has defined blocked reads (FF) / discarded writes. FF46 remains
    # readable and can restart DMA. Other conflicts need actual bus arbitration.
    return f'max({clamp(f"var(--{key}) - 65407,65535 - var(--{key})")}, {clamp(f"var(--{key}) - 65023,65184 - var(--{key})")}, max(0,1 - abs(var(--{key}) - {DMA})))'


def circuit(equals):
    expr = {
        'dma-live': f'calc(max({clamp("160 - var(--dma-index)")},min(1,var(--dma-pending))))',
        'dma-cycles': 'calc(var(--timer-cycles) / 4)',
        'dma-restart': f'calc(min(1,var(--dma-pending)) * {clamp("var(--dma-cycles) - var(--dma-pending) + 1")})',
        'dma-old-count': 'calc(min(160 - var(--dma-index),var(--dma-cycles),min(1,var(--dma-pending)) * max(0,var(--dma-pending) - 1) + (1 - min(1,var(--dma-pending))) * var(--dma-cycles)))',
        'dma-new-count': 'calc(var(--dma-restart) * (var(--dma-cycles) - var(--dma-pending) + 1))',
        'dma-hit': f'calc(var(--enabled) * var(--writing) * (({equals("address",DMA)}) + var(--word) * ({equals("address2",DMA)})))',
        'dma-data': f'calc(({equals("address",DMA)}) * var(--write) + var(--word) * ({equals("address2",DMA)}) * var(--write2))',
        'dma-return': 'calc('+' + '.join(equals('opcode',op) for op in (0xC0,0xC8,0xD0,0xD8,0xC9,0xD9))+')',
        'dma-rmw': f'calc(({equals("opcode",0x34)}) + ({equals("opcode",0x35)}) + ({equals("opcode",0xCB)}) * var(--cb-mutate))',
        'dma-read-offset': 'calc(max(1,var(--duration) / 4 - var(--word) - var(--dma-return) - var(--dma-rmw)))',
        'dma-read-offset2': 'calc(var(--dma-read-offset) + 1)',
        'dma-write-offset': f'calc(max(1,var(--duration) / 4 - var(--word) * ({equals("opcode",8)}) - var(--irq)))',
        'dma-write-offset2': f'calc(max(1,var(--duration) / 4 - var(--word) * (1 - ({equals("opcode",8)})) - var(--irq)))',
    }
    for access in ('read','read2','write','write2'):
        offset=access[:-1]+'-offset2' if access.endswith('2') else access+'-offset'
        expr[f'dma-busy-{access}']=f'calc({busy(f"var(--dma-{offset})")})'
    states = {
        f'm{DMA}': (0, f'calc(var(--m{DMA}) + var(--dma-hit) * (var(--dma-data) - var(--m{DMA})))'),
        'dma-page': (0, f'calc(var(--dma-page) + var(--dma-restart) * (var(--m{DMA}) - var(--dma-page)))'),
        'dma-index': (160, 'calc(var(--dma-restart) * var(--dma-new-count) + (1 - var(--dma-restart)) * (var(--dma-index) + var(--dma-old-count)))'),
        'dma-pending': (0, 'calc(var(--dma-hit) * 2 + (1 - var(--dma-hit)) * max(0,var(--dma-pending) - var(--dma-cycles)))'),
    }
    # Evaluate the packed expression only inside each byte calculation. A
    # typed intermediate can serialize large calc() results with rounded digits
    # in Chromium, even when its registered syntax is <integer>.
    for i in range(160):
        old_hit=f'{clamp(f"{i+1} - var(--dma-index)")} * {clamp(f"var(--dma-index) + var(--dma-old-count) - {i}")}'
        new_hit=clamp(f"var(--dma-new-count) - {i}")
        old_byte=f'mod(round(down,var(--o{i//4}) / {256**(i%4)}),256)'
        new_byte=f'mod(round(down,var(--n{i//4}) / {256**(i%4)}),256)'
        expr[f'dma-oam{i}'] = f'calc(({new_hit}) * ({new_byte}) + (1 - ({new_hit})) * (({old_hit}) * ({old_byte}) + (1 - ({old_hit})) * var(--m{0xFE00+i})))'
    return expr, states


def rom_words(rom,page):
    def byte(offset):
        a=page*256+offset
        return rom.data[a-rom.base] if offset<160 and rom.base<=a<rom.end else 255
    return tuple(str(sum(byte(i+j)*256**j for j in range(4))) for i in range(0,160,4))


def source_pages(memory_words):
    """Pack two RAM words without materializing a lossy typed intermediate."""
    allocated=set(memory_words)
    def word(a):return f'var(--{word_name(a)})' if a in allocated else '65535'
    return {page:tuple(f'{word(a)} + 65536*{word(a+2)}'
                      for a in range(page*256,page*256+160,4))
            for page in sorted({a//256 for a in allocated})}


def source_circuit(rom, memory_words, choose, phased):
    """Select a source page once; fixed destination offsets avoid 160 bus decoders."""
    expressions, roots, rules, declarations = {}, set(), [], []
    pages = source_pages(memory_words)
    for lane, source in [('old','var(--dma-page)'),('new',f'var(--m{DMA})')]:
        prefix=f'dma-{lane}'
        slot_prefix='o' if lane=='old' else 'n'
        # DMG pages E0..FF mirror C0..DF, including FE/FF (Mooneye sources-GS).
        logical=f'({source}) - 32 * {clamp(f"({source}) - 223")}'
        physical=rom.physical(f'({logical}) * 256')
        cart=f'{clamp(f"({logical}) - 159,192 - ({logical})")}'
        physical_ram=rom.ram_physical(f'({logical}) * 256') if rom.ram_size else '0'
        memory=f'max({clamp(f"({logical}) - 127,160 - ({logical})")},{clamp(f"({logical}) - 191,224 - ({logical})")})'
        expressions[prefix+'-page']=f'calc(round(down,((1 - ({memory}) - ({cart})) * ({physical}) + ({memory}) * ({logical}) * 256 + ({cart}) * ({physical_ram})) / 256))'
        expressions[prefix+'-present']=f'calc(1 - ({cart}) * (1 - var(--mbc-ram-enabled)))' if rom.ram_size else f'calc(1 - ({cart}))'
        expressions[prefix+'-reading']=f'calc(min(1,var(--dma-{lane}-count)))'
        # ROM physical pages can overlap logical VRAM/WRAM pages. Encode ROM
        # and RAM address spaces separately in the selector.
        expressions[prefix+'-page']=expressions[prefix+'-page'][:-1] + f' + {ROM_PAGE_SPACE} * (1 - ({memory}) - ({cart})))'
        for i in range(SOURCE_WORDS):
            name=f'{slot_prefix}{i}'
            declarations.append(f'@property --{name} {{syntax:"*";inherits:false;initial-value:4294967295;}}')
            roots.add(name)
            expressions[name]='4294967295'
        if phased:
            grouped=defaultdict(list)
            for page,values in pages.items():
                grouped[values].append(page)
            for page in range(rom.base//256,(rom.end+255)//256):
                values=rom_words(rom,page)
                grouped[values].append(page+ROM_PAGE_SPACE)
            for values,group in grouped.items():
                assigns=''.join(f'--{slot_prefix}{i}:'+ (value if value.lstrip('-').isdigit() else f'calc({value})')+';' for i,value in enumerate(values) if value!='4294967295')
                if not assigns:continue
                matches=' or '.join(f'style(--{prefix}-page:calc({page}))' for page in group)
                rules.append(f'@container style(--{prefix}-reading:1) and style(--{prefix}-present:1) and ({matches}) {{.pipeline-read > .pipeline-data {{{assigns}}}}}')
        else:
            # Compact single-step fixtures also exercise the unphased decoder.
            allpages=dict(pages)
            for page in range(rom.base//256,(rom.end+255)//256):
                allpages[page+ROM_PAGE_SPACE]=rom_words(rom,page)
            for i in range(SOURCE_WORDS):
                selected=choose(prefix+'-page',{p:v[i] for p,v in allpages.items() if v[i]!='4294967295'},4294967295)
                expressions[f'{slot_prefix}{i}']=f'calc(4294967295 + var(--{prefix}-present) * (({selected}) - 4294967295))'
    return expressions,roots,'\n'.join(declarations+rules)
