"""Combinational DMG object composition from committed OAM/VRAM, not a PPU trace."""


def mini_cells(extra):
    return ''.join(f'<div class="bg-cell {extra}" style="--bg-x:{x};--bg-y:{y}">'
                   '<div class="bg-tile-address"><div class="bg-paint"></div></div></div>'
                   for y in range(3) for x in range(2))


def markup():
    result = []
    for i in range(40):
        address = 0xFE00 + 4*i
        attributes = ''.join(f'--obj-{key}:var(--m{address+j},0);'
                             for j,key in enumerate(('raw-y','raw-x','index','flags')))
        lines = []
        for y in range(16):
            # Selection uses Y only, before X priority or pixel transparency.
            earlier = [f'max(0,min(1,var(--obj-raw-y) + {y} - var(--m{0xFE00+4*j},0) + 1,'
                       f'var(--m{0xFE00+4*j},0) + var(--obj-height) - var(--obj-raw-y) - {y}))'
                       for j in range(i)]
            lines.append(f'--obj-line{y}:max(0,min(1,10 - ({" + ".join(earlier) or "0"})));')
        result.append(f'<div class="obj" style="{attributes}--obj-order:{i}"><div class="obj-data">'
                      f'<div class="obj-paint" style="{"".join(lines)}">'
                      '<div class="obj-bg"><div class="obj-background">' + mini_cells('obj-bg-cell') +
                      '</div><div class="obj-window">' + mini_cells('obj-window-cell') +
                      '</div></div></div></div></div>')
    return ''.join(result)


def stylesheet():
    rules = []
    for name in ('raw-y','raw-x','index','flags','height','tall','flip-x','flip-y','palette','behind','visible','x','y'):
        rules.append(f'@property --obj-{name} {{syntax:"<integer>";inherits:true;initial-value:0;}}')
    for name in ['tile'] + [f'line{y}' for y in range(16)]:
        rules.append(f'@property --obj-{name} {{syntax:"<integer>";inherits:false;initial-value:0;}}')
    rules.append('''
.obj {position:absolute;overflow:hidden;container-name:object;
 --obj-tall:mod(round(down,var(--m65344) / 4),2);--obj-height:calc(8 + 8 * var(--obj-tall));
 --obj-x:calc(var(--obj-raw-x) - 8);--obj-y:calc(var(--obj-raw-y) - 16);
 --obj-flip-x:mod(round(down,var(--obj-flags) / 32),2);
 --obj-flip-y:mod(round(down,var(--obj-flags) / 64),2);
 --obj-behind:round(down,var(--obj-flags) / 128);
 --obj-palette:calc((1 - mod(round(down,var(--obj-flags) / 16),2)) * var(--m65352,0) + mod(round(down,var(--obj-flags) / 16),2) * var(--m65353,0));
 --obj-visible:calc(var(--bg-lcd) * mod(round(down,var(--m65344) / 2),2) * max(0,min(1,var(--obj-raw-x),168 - var(--obj-raw-x),var(--obj-raw-y) + var(--obj-height) - 16,160 - var(--obj-raw-y))));
 left:calc(var(--obj-x) * 100% / 160);width:5%;
 top:calc(var(--obj-y) * 100% / 144);height:calc(var(--obj-height) * 100% / 144);
 z-index:calc((256 - var(--obj-raw-x)) * 40 + 40 - var(--obj-order));}
.obj-data {width:100%;height:100%;container-name:object-tile;
 --obj-tile:calc(var(--obj-index) - var(--obj-tall) * mod(var(--obj-index),2));}
.obj-paint {position:relative;width:100%;height:calc(1600% / var(--obj-height));}
@container object style(--obj-visible:0) {.obj-data {display:none;}}
.obj-bg,.obj-background,.obj-window {position:absolute;inset:0;overflow:hidden;}
.obj-bg {--bg-sx:calc(var(--obj-x) + var(--m65347));--bg-sy:calc(var(--obj-y) + var(--m65346));
 --window-visible:calc(mod(round(down,var(--m65344) / 32),2) * max(0,min(1,167 - var(--m65355,0),144 - var(--m65354,0))));
 --obj-cut-x:clamp(0%,calc((var(--m65355,0) - 7 - var(--obj-x)) * 100% / 8),100%);
 --obj-cut-y:clamp(0%,calc((var(--m65354,0) - var(--obj-y)) * var(--window-visible) * 100% / 16 + (1 - var(--window-visible)) * 100%),100%);}
@container object style(--obj-behind:0) {.obj-bg {display:none;}}
@container bg-view style(--bg-visible:0) {.obj-bg {display:none;}}
.obj-background {mask:linear-gradient(#000,#000) 0 0 / 100% var(--obj-cut-y) no-repeat,
 linear-gradient(#000,#000) 0 0 / var(--obj-cut-x) 100% no-repeat;}
.obj-bg-cell {left:calc((8 * var(--bg-x) - mod(var(--bg-sx),8)) * 100% / 8);
 right:calc(100% - (8 * (var(--bg-x) + 1) - mod(var(--bg-sx),8)) * 100% / 8);
 top:calc((8 * var(--bg-y) - mod(var(--bg-sy),8)) * 100% / 16);
 bottom:calc(100% - (8 * (var(--bg-y) + 1) - mod(var(--bg-sy),8)) * 100% / 16);}
.obj-window {container-name:object-window;
 --bg-sx:max(0,calc(var(--obj-x) - var(--m65355,0) + 7));--bg-sy:max(0,calc(var(--obj-y) - var(--m65354,0)));
 --bg-map:mod(round(down,var(--m65344) / 64),2);
 clip-path:inset(var(--obj-cut-y) 0 0 var(--obj-cut-x));}
@container object-window style(--window-visible:0) {.obj-window-cell {display:none;}}
.obj-window-cell {left:calc((max(0,var(--m65355,0) - 7 - var(--obj-x)) + 8 * var(--bg-x) - mod(var(--bg-sx),8)) * 100% / 8);
 right:calc(100% - (max(0,var(--m65355,0) - 7 - var(--obj-x)) + 8 * (var(--bg-x) + 1) - mod(var(--bg-sx),8)) * 100% / 8);
 top:calc((max(0,var(--m65354,0) - var(--obj-y)) + 8 * var(--bg-y) - mod(var(--bg-sy),8)) * 100% / 16);
 bottom:calc(100% - (max(0,var(--m65354,0) - var(--obj-y)) + 8 * (var(--bg-y) + 1) - mod(var(--bg-sy),8)) * 100% / 16);}
''')
    for tile in range(256):
        values = []
        for y in range(16):
            rows = [y, max(0,7-y), 15-y]
            normal, short, tall = [f'var(--vram{0x8000+tile*16+r*2})' for r in rows]
            values.append(f'--obj-row{y}:calc((1 - var(--obj-flip-y)) * {normal} + var(--obj-flip-y) * ((1 - var(--obj-tall)) * {short} + var(--obj-tall) * {tall}));')
        rules.append(f'@container object-tile style(--obj-tile:calc({tile})) {{.obj-paint {{{"".join(values)}}}}}')
    declarations, masks, layers = [], [], []
    colors = [(177,195,126),(139,175,98),(82,117,71),(49,69,44)]
    for y in range(16):
        mask_stops, color_stops, bridges = [], [], []
        for x in range(8):
            n = y*8+x
            for lane in (0,1):
                rules.append(f'@property --write-word-{lane}-{n} {{syntax:"<integer>";inherits:false;initial-value:0;}}')
            bit = f'pow(2,(1 - var(--obj-flip-x)) * {7-x} + var(--obj-flip-x) * {x})'
            ident = f'(mod(round(down,var(--obj-row{y}) / ({bit})),2) + 2 * mod(round(down,var(--obj-row{y}) / (256 * ({bit}))),2))'
            declarations.append(f'--write-word-0-{n}:calc({ident});--write-word-1-{n}:mod(round(down,var(--obj-palette) / pow(4,var(--write-word-0-{n}))),4);')
            channels = ['calc(' + ' + '.join(f'{colors[s][c]} * max(0,1 - abs(var(--write-word-1-{n}) - {s}))' for s in range(4)) + ')' for c in range(3)]
            stop = f' {x*12.5:g}% {(x+1)*12.5:g}%'
            mask_stops.append(f'rgb(0 0 0 / calc(min(1,var(--write-word-0-{n})) * var(--obj-line{y})))' + stop)
            if y < 15:
                bridges.append(f'rgb(0 0 0 / calc(min(1,var(--write-word-0-{n}),var(--write-word-0-{n+8})) * var(--obj-line{y}) * var(--obj-line{y+1})))' + stop)
            color_stops.append(f'rgb({" ".join(channels)})' + stop)
        # The bottom mask row may rasterize shorter than a fractional box.
        # Extend it under the wrapper's clip, never into another visible row.
        extension = '1' if y==15 else '(1 - var(--obj-tall))' if y==7 else '0'
        position = f' 0 calc({y*100/15:.8f}% + {y/15:.8f}px * {extension}) / 100% calc(6.25% + 1px * {extension}) no-repeat'
        masks.append('linear-gradient(to right,' + ','.join(mask_stops) + ')' + position)
        # Bridge only two adjacent opaque pixels. Extending every row would
        # incorrectly cover transparent pixels below; no bridge leaves seams
        # when the two independently antialiased mask edges are composited.
        if bridges:
            masks.append('linear-gradient(to right,' + ','.join(bridges) + ')'
                         + f' 0 calc({(y+1)*6.25:g}% + {(y+1)/8-1:g}px) / 100% 2px no-repeat')
        color_position = f' 0 calc({y*100/15:.8f}% + {y/15:.8f}px) / 100% calc(6.25% + 1px) no-repeat'
        layers.append('linear-gradient(to right,' + ','.join(color_stops) + ')' + color_position)
    rules.append('.obj-paint {' + ''.join(declarations) + 'background:' + ','.join(reversed(layers)) + ';mask:' + ','.join(reversed(masks)) + ';}')
    return '\n'.join(rules)
