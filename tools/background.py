"""CSS-only committed-memory background view; no ROM execution or pixel traces."""

SCY, SCX = 0xFF42, 0xFF43
WY, WX = 0xFF4A, 0xFF4B


def install(out):
    """Attach the optional view to a generated shell, before offline inlining."""
    import re
    document = (out / 'index.html').read_text()
    def body(match):
        tag = match.group()
        classes = 'background-mode ' + ('' if 'tile-mode' in tag else 'tile-mode ')
        return tag.replace('class="', 'class="' + classes, 1) if 'class="' in tag else tag[:-1] + ' class="background-mode tile-mode">'
    document = re.sub(r'<body\b[^>]*>', body, document, count=1)
    document = re.sub(r'<div class="tile-grid".*?</div>', lambda _: markup(), document)
    document = document.replace('<span class="passed">TEST PASSED</span>', '')
    document = document.replace('</head>', '<link rel="stylesheet" href="background.css"></head>')
    (out / 'index.html').write_text(document)
    names = set()
    for source in out.glob('*.css'):
        if source.name != 'background.css':
            names.update(re.findall(r'(--[a-zA-Z0-9_-]+)\s*:', source.read_text()))
    keep = {f'--m{address}' for address in (0xFF40,SCY,SCX,0xFF47,0xFF48,0xFF49,WY,WX,*range(0xFE00,0xFEA0))}
    # CPU clock/copy variables must not invalidate every tile on each idle tick.
    boundary = '.bg-view{' + ''.join(f'{name}:initial;' for name in sorted(names)
        if name not in keep and not name.startswith('--vram')) + '}'
    (out / 'background.css').write_text(stylesheet() + boundary + '\n.background-mode .tile-preview{gap:0}.background-mode .tile-preview>span{display:none}\n')


def markup():
    import objects
    def cells(rows, extra=''):
        return ''.join(f'<div class="bg-cell{extra}" style="--bg-x:{x};--bg-y:{y}">'
                       '<div class="bg-tile-address"><div class="bg-paint"></div></div></div>'
                       for y in range(rows) for x in range(21))
    # Background needs a spare row/column for fine scrolling. The window begins
    # at its own origin, independent of SCX/SCY; clip its leftmost seven pixels.
    return ('<div class="bg-view" role="img" aria-label="160 by 144 background, window and object memory view">'
            + cells(19) + '<div class="window-plane">' + cells(18, ' window-cell') + '</div>' + objects.markup() + '</div>')


def stylesheet():
    import objects
    rules = [f'@property --bg-{name} {{syntax:"<integer>";inherits:true;initial-value:0;}}' for name in ("sx","sy","map","unsigned","visible","lcd")]
    for name in ['map-index', 'page', 'slot', 'lane', 'word', 'id', 'tile']:
        rules.append(f'@property --bg-{name} {{syntax:"<integer>";inherits:false;initial-value:0;}}')
    # Anchor both edges to the same grid: a separately rounded width/height
    # can leave a one-pixel gap at fractional sizes and page origins.
    rules.append('''
.bg-view {position:relative;width:100%;height:100%;overflow:hidden;container-name:bg-view;
 background:rgb(calc(212 - 35 * var(--bg-lcd)) calc(222 - 27 * var(--bg-lcd)) calc(170 - 44 * var(--bg-lcd)));
 --bg-sx:var(--m65347);--bg-sy:var(--m65346);
 --bg-map:mod(round(down,var(--m65344) / 8),2);
 --bg-unsigned:mod(round(down,var(--m65344) / 16),2);}
.bg-cell {position:absolute;
 left:calc((8 * var(--bg-x) - mod(var(--bg-sx),8)) * 100% / 160);
 top:calc((8 * var(--bg-y) - mod(var(--bg-sy),8)) * 100% / 144);
 right:calc(100% - (8 * (var(--bg-x) + 1) - mod(var(--bg-sx),8)) * 100% / 160);
 bottom:calc(100% - (8 * (var(--bg-y) + 1) - mod(var(--bg-sy),8)) * 100% / 144);
 --bg-map-index:calc(1024 * var(--bg-map) + 32 * mod(round(down,var(--bg-sy) / 8) + var(--bg-y),32) + mod(round(down,var(--bg-sx) / 8) + var(--bg-x),32));
 --bg-page:round(down,var(--bg-map-index) / 32);
 --bg-slot:mod(round(down,var(--bg-map-index) / 2),16);
 --bg-lane:mod(var(--bg-map-index),2);
 --bg-selected-slot:var(--bg-slot);--bg-selected-lane:var(--bg-lane);
 container-name:bg-map-address;}
.bg-tile-address,.bg-paint {width:100%;height:100%;}
.bg-tile-address {container-name:bg-tile-address;
 --bg-id:mod(round(down,var(--bg-word) / pow(256,var(--bg-selected-lane))),256);
 --bg-tile:calc(var(--bg-id) + 256 * (1 - var(--bg-unsigned)) * (1 - round(down,var(--bg-id) / 128)));}
''')
    rules.append('''
@property --window-visible {syntax:"<integer>";inherits:true;initial-value:0;}
.window-plane {position:absolute;inset:0;overflow:hidden;container-name:window-plane;
 --bg-sx:0;--bg-sy:0;--bg-map:mod(round(down,var(--m65344) / 64),2);
 --window-visible:calc(mod(round(down,var(--m65344) / 32),2) * max(0,min(1,167 - var(--m65355,0))) * max(0,min(1,144 - var(--m65354,0))));}
.window-cell {
 left:calc((var(--m65355,0) - 7 + 8 * var(--bg-x)) * 100% / 160);
 right:calc(100% - (var(--m65355,0) - 7 + 8 * (var(--bg-x) + 1)) * 100% / 160);
 top:calc((var(--m65354,0) + 8 * var(--bg-y)) * 100% / 144);
 bottom:calc(100% - (var(--m65354,0) + 8 * (var(--bg-y) + 1)) * 100% / 144);}
@container window-plane style(--window-visible:0) {.window-cell {display:none;}}
''')
    # Select one of 16 packed map words locally; one fewer DOM level matters
    # when a full CPU state is inherited by hundreds of visible tile slots.
    for page in range(64):
        terms = [f'max(0,1 - abs(var(--bg-selected-slot) - {i})) * var(--vram{0x9800+page*32+i*2})' for i in range(16)]
        rules.append(f'@container bg-map-address style(--bg-page:{page}) {{.bg-tile-address {{--bg-word:calc({" + ".join(terms)});}}}}')
    for tile in range(384):
        values = ''.join(f'--bg-row{y}:var(--vram{0x8000+tile*16+y*2});' for y in range(8))
        # calc() normalizes the query value to match the computed integer.
        # Bare integers failed Chromium comparisons for signed-mode tiles >256.
        rules.append(f'@container bg-tile-address style(--bg-tile:calc({tile})) {{.bg-paint {{{values}}}}}')
    # Reuse the CPU's non-inheriting integer calculation slots locally.
    # Materializing each shade prevents repeated gradient expression expansion
    # without adding 64 global property registrations to manual input banks.
    for pixel in range(64):
        rules.append(f'@property --write-word-0-{pixel} {{syntax:"<integer>";inherits:false;initial-value:0;}}')
        rules.append(f'@property --write-word-1-{pixel} {{syntax:"<integer>";inherits:false;initial-value:0;}}')
    declarations, layers, masks = [], [], []
    colors = [(177,195,126),(139,175,98),(82,117,71),(49,69,44)]
    for y in range(8):
        stops, mask_stops, bridges = [], [], []
        for x in range(8):
            pixel, bit = y*8+x, 2**(7-x)
            color_id = f'(mod(round(down,var(--bg-row{y}) / {bit}),2) + 2 * mod(round(down,var(--bg-row{y}) / {256*bit}),2))'
            declarations.append(f'--write-word-1-{pixel}:calc({color_id});--write-word-0-{pixel}:mod(round(down,var(--m65351) / pow(4,var(--write-word-1-{pixel}))),4);--bg-shade{pixel}:var(--write-word-0-{pixel});')
            channels = ['calc(' + ' + '.join(f'{colors[s][c]} * max(0,1 - abs(var(--bg-shade{pixel}) - {s}))' for s in range(4)) + ')' for c in range(3)]
            extent=f' {x*12.5:g}% {(x+1)*12.5:g}%'
            stops.append(f'rgb({" ".join(channels)})'+extent)
            mask_stops.append(f'rgb(0 0 0 / min(1,var(--write-word-1-{pixel})))'+extent)
            if y<7:
                bridges.append(f'rgb(0 0 0 / min(1,var(--write-word-1-{pixel}),var(--write-word-1-{pixel+8})))'+extent)
        layers.append(f'linear-gradient(to right,{",".join(stops)}) 0 calc({y*100/7:.8f}% + {y/7:.8f}px) / 100% calc(12.5% + 1px) no-repeat')
        mask_position = '100% + 1px' if y==7 else f'{y*100/7:.8f}%'
        mask_height = '12.5% + 1px' if y==7 else '12.5%'
        masks.append(f'linear-gradient(to right,{",".join(mask_stops)}) 0 calc({mask_position}) / 100% calc({mask_height}) no-repeat')
        if bridges:
            masks.append(f'linear-gradient(to right,{",".join(bridges)}) 0 calc({(y+1)*12.5:g}% + {(y+1)/4-1:g}px) / 100% 2px no-repeat')
    # Each row extends beneath the next row by one pixel; later rows paint on
    # top. Compensate percentage positioning for that extra height so native
    # pixels remain exact while fractional rasterization cannot expose gaps.
    rules.append('.bg-paint {' + ''.join(declarations) + 'background:' + ','.join(reversed(layers)) + ';}')
    rules.append('.obj-bg .bg-paint {mask:' + ','.join(reversed(masks)) + ';}')
    # Blanking is independent of BGP. This is not an LCD startup/frame latch.
    rules.append('''
.bg-view {--bg-lcd:round(down,var(--m65344) / 128);--bg-visible:calc(var(--bg-lcd) * mod(var(--m65344),2));}
@container bg-view style(--bg-visible:0) {.bg-cell {display:none;}}
''')
    # The inspector is intentionally paused in continuously clocked modes.
    # Updating its full inherited VRAM graph on each LCD idle batch exceeded
    # WebKit's 6 GiB test cap. Hiding this combinational view retains no state.
    rules.append("""
.background-mode .halt-message .stopped{display:inline-block}
@supports (animation-timeline: --memory) and (timeline-scope: --memory) and (width:calc(1px * mod(round(down, abs(-3), 1), 2) * sign(1))) {
 @container style(--automatic-style:1) {
  @container style(--clocked:1) {
   body.background-mode[data-automatic] .power:checked ~ .clock .tile-preview {display:none;}
   body.background-mode[data-automatic] .power:checked ~ .clock .on-screen {display:flex;}
   body.background-mode[data-automatic] .power:checked ~ .clock .on-screen::after {content:"PAUSE TO VIEW BACKGROUND";font-size:10px;}
  }
 }
}
""")
    rules.append(objects.stylesheet())
    return '\n'.join(rules)
