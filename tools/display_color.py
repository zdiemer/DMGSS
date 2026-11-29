"""Exact CSS RGB channels for the four integer display shades."""

COLORS = ((177, 195, 126), (139, 175, 98), (82, 117, 71), (49, 69, 44))


def shade_rgb(shade):
    """Use slope changes instead of four equality gates per color channel.

    Callers have already decoded BGP/OBP to an integer shade in 0..3. Each
    segment lands exactly on the same palette entry, with integer arithmetic.
    This is display-color selection, not ROM execution or pixel precomputation.
    """
    channels = []
    for channel in range(3):
        terms = [str(COLORS[0][channel])]
        previous_slope = 0
        for index in range(1, 4):
            slope = COLORS[index][channel] - COLORS[index - 1][channel]
            coefficient = slope - previous_slope
            previous_slope = slope
            if coefficient:
                value = shade if index == 1 else f'max(0,{shade} - {index - 1})'
                terms.append(f'{"+" if coefficient > 0 else "-"} {abs(coefficient)} * {value}')
        channels.append('calc(' + ' '.join(terms) + ')')
    return 'rgb(' + ' '.join(channels) + ')'
