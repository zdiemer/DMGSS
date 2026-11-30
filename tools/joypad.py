"""DMG JOYP matrix and falling-edge requests, evaluated entirely in CSS.

Input is a retained byte: directions in bits 0..3, A/B/Select/Start in 4..7.
Browser controls request a new byte at a continuation boundary. No CPU stage
reads the live controls; changing a button cannot replay an in-flight batch.
"""
JOYP = 0xFF00
BUTTONS = ('right', 'left', 'up', 'down', 'a', 'b', 'select', 'start')


def lines(selection, held):
    terms = []
    for bit in range(4):
        direction = f'(1 - mod({selection},2)) * mod(round(down,({held}) / {1 << bit}),2)'
        action = f'(1 - round(down,({selection}) / 2)) * mod(round(down,({held}) / {1 << (bit+4)}),2)'
        terms.append(f'(1 - max({direction},{action})) * {1 << bit}')
    return ' + '.join(terms)


def falling(old, new):
    return 'min(1,' + ' + '.join(f'mod(round(down,({old}) / {1 << bit}),2) * (1 - mod(round(down,({new}) / {1 << bit}),2))' for bit in range(4)) + ')'


def circuit(equals):
    expr = {
        'joypad-select': f'calc(mod(round(down,var(--m{JOYP}) / 16),4))',
        'joypad-current': f'calc({lines("var(--joypad-select)", "var(--joypad-held)")})',
        'joypad-read': 'calc(192 + 16 * var(--joypad-select) + var(--joypad-current))',
        'joypad-active': 'calc(var(--run,1) * (1 - var(--fault)) * (1 - (1 - var(--sleeping)) * var(--invalid)))',
        'joypad-read-request': f'calc(var(--joypad-active) * {falling("var(--joypad-lines)", "var(--joypad-current)")})',
        'joypad-hit': f'calc(var(--enabled) * var(--writing) * (({equals("bus-address",JOYP)}) + var(--word) * ({equals("bus-address2",JOYP)})))',
        'joypad-data': f'calc(({equals("bus-address",JOYP)}) * var(--write) + var(--word) * ({equals("bus-address2",JOYP)}) * var(--write2))',
        'joypad-new-select': 'calc(var(--joypad-select) + var(--joypad-hit) * (mod(round(down,var(--joypad-data) / 16),4) - var(--joypad-select)))',
        'joypad-new-lines': f'calc({lines("var(--joypad-new-select)", "var(--joypad-held)")})',
        'joypad-write-request': f'calc(var(--joypad-hit) * {falling("var(--joypad-current)", "var(--joypad-new-lines)")})',
    }
    states = {
        f'm{JOYP}': (255, f'calc(var(--m{JOYP}) + var(--joypad-active) * (192 + 16 * var(--joypad-new-select) + var(--joypad-new-lines) - var(--m{JOYP})))'),
        'joypad-held': (0, 'var(--joypad-held)'),
        'joypad-lines': (15, 'calc(var(--joypad-lines) + var(--joypad-active) * (var(--joypad-new-lines) - var(--joypad-lines)))'),
    }
    return expr, states


def install(html, initial=None):
    """Continuation modes use native toggle controls; portable keeps its shell."""
    held=(initial or {}).get('joypad-held',0)
    inputs = ''.join(f'<input class="sr-only joypad-input" type="checkbox" id="joy-{name}" autocomplete="off" aria-label="Hold {name.title()}"{checked}>' for bit,name in enumerate(BUTTONS) for checked in [' checked' if held & (1 << bit) else ''])
    html = html.replace('<input class="sr-only power"', inputs + '<input class="sr-only power"')
    for name, glyph in [('up','▲'),('left','◀'),('right','▶'),('down','▼')]:
        html = html.replace(f'<button class="{name}" disabled aria-label="{name.title()}">{glyph}</button>', f'<label class="{name} joy-button" for="joy-{name}">{glyph}</label>')
    for name in ('a','b'):
        html = html.replace(f'<button disabled>{name.upper()}</button>', f'<label class="joy-button" for="joy-{name}">{name.upper()}</label>')
    html = html.replace('Directional controls (not connected yet)', 'Directional toggle controls')
    html = html.replace('<div class="lower-controls">', '<div class="joy-system"><label class="joy-button" for="joy-select">SELECT</label><label class="joy-button" for="joy-start">START</label></div><p class="joy-hint">Tap to hold; tap again to release. Buttons are sampled at the next completed batch. Keyboard: Tab to a button, then Space.</p><div class="lower-controls">')
    return html


def control_css():
    rules = ['.clock {' + ''.join(f'--joy-request-{n}:0;' for n in BUTTONS) + '--joypad-requested:calc(' + ' + '.join(f'var(--joy-request-{n}) * {1 << bit}' for bit,n in enumerate(BUTTONS)) + ');}']
    for n in BUTTONS:
        rules.append(f'#joy-{n}:checked ~ .clock {{--joy-request-{n}:1}}')
        rules.append(f'#joy-{n}:checked ~ .clock label[for="joy-{n}"] {{box-shadow:inset 0 3px 4px #0008;filter:brightness(1.3)}}')
        rules.append(f'#joy-{n}:focus-visible ~ .clock label[for="joy-{n}"] {{outline:3px solid #dfab60;outline-offset:4px}}')
    rules.append('.joy-button {cursor:pointer;touch-action:manipulation;user-select:none;display:grid;place-items:center}.joy-system {display:flex;gap:1rem;justify-content:center;margin-top:1.2rem}.joy-system label {background:#46494b;color:#eee;border-radius:2rem;padding:.5rem .9rem;font-size:.7rem}.joy-hint {font-size:.7rem;line-height:1.5;color:#484c49;max-width:28rem;margin:1rem auto}')
    return '\n'.join(rules)


def output_css(selector):
    return ('@property --joypad-input-snapshot {syntax:"<integer>";inherits:false;initial-value:0;}'
            '@property --joypad-input-pending {syntax:"<integer>";inherits:true;initial-value:0;}' + selector +
            ' {--joypad-input-snapshot:calc(var(--next-joypad-held) + var(--run,0) * (1 - var(--fault)) * (var(--joypad-requested) - var(--next-joypad-held)));'
            '--joypad-held:var(--joypad-input-snapshot);--joypad-input-pending:min(1,abs(var(--joypad-held) - var(--next-joypad-held)))}')
