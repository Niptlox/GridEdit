"""Editor-facing tiles, with ordinary uint32 ports and no external resources."""
from .indicator_art import indicator_image, pixel_rgba, surface_from_rgba


def key_info(key):
    parts = key.split('_')
    if len(parts) == 3 and parts[0] in ('digit', 'operation', 'weight') and parts[2] in ('on', 'off'):
        try:
            value = int(parts[1])
        except ValueError:
            return None
        if value in (range(11) if parts[0] == 'digit' else range(1, 5) if parts[0] == 'operation' else (1, 2, 4, 8)):
            return parts[0], value, parts[2] == 'on'
    return None


def display_base(key):
    base = key.partition(':')[0]
    return base if base in ('display_dec', 'display_bin', 'display_signed', 'display_bin_signed', 'register_u32') else None


def display_value(key):
    value = int(key.partition(':')[2] or '0')
    if key.startswith('display_bin_signed') and value >= 2**31:
        return '-' + format(2**32-value, '04b')
    if key.startswith('display_bin'):
        return format(value, '04b')
    if key.startswith(('display_signed', 'display_bin_signed')) and value >= 2**31:
        value -= 2**32
    return str(value)


def pixel_image(active=False, glow=False):
    return surface_from_rgba(pixel_rgba(active, glow), 16)


def register_properties():
    return {'input': [2, 1], 'output': [0], 'memory': True,
            'show_word': True, 'label': 'Register uint32: data below, write right, Q above'}


def pixel_properties(base, hold):
    label = 'Pixel: top + left = 1' if not hold else 'Pixel: 16-tick persistence'
    return {'input': [0, 3], 'output': [2, 1], 'op': 'pixel',
            'states': (base + '_off', base + '_on'), 'hold': hold, 'label': label}


def pixel_base(key):
    for base in ('pixel', 'pixel_glow'):
        if key in (base + '_off', base + '_on'):
            return base + '_off'
    return None


def image(label, ports_in=(), ports_out=(), active=False, side=16, kind='gate'):
    import pygame as pg
    surface = pg.Surface((side, side), pg.SRCALPHA)
    s = side / 16
    def rect(color, r):
        pg.draw.rect(surface, color, tuple(round(n*s) for n in r))
    rect('#182b3a', (0, 0, 16, 16))
    rect('#243e4c' if not active else '#236b50', (1, 1, 14, 14))
    rect('#597b83' if not active else '#9aebac', (2, 2, 12, 12))
    rect('#203744' if kind != 'comment' else '#51462c', (3, 3, 10, 10))
    for port in ports_in + ports_out:
        r = ((7,0,2,3),(13,7,3,2),(7,13,2,3),(0,7,3,2))[port]
        rect('#a7dbb7' if port in ports_out else '#9cc5dc', r)
    font = pg.font.SysFont('dejavusans,arial', max(5, round(side * .54)), bold=True)
    text = font.render(label, True, '#ecf8ed' if active else '#e3e9ea')
    max_width = max(1, round(side * .83))
    if text.get_width() > max_width:
        text = pg.transform.smoothscale(text, (max_width, text.get_height()))
    surface.blit(text, text.get_rect(center=(side//2, side//2)))
    return surface


def install(tiles):
    import pygame as pg
    if not pg.font.get_init():
        pg.font.init()
    def add(key, label, prop, group, active=False, visible=True, kind='gate'):
        ins, outs = tuple(prop.get('input', ())), tuple(prop.get('output', ()))
        # Rotate the connectors, but keep the written label upright.
        images = [image(label, tuple((p+r)%4 for p in ins), tuple((p+r)%4 for p in outs), active, kind=kind) for r in range(4)]
        tiles.add_tile(key, images, dict(prop, label=prop.get('label', label)))
        if visible:
            group['tiles'].append(key)
        else:
            tiles.lst_tilekeys_of_groups.remove(key)
    groups = {name: {'title': name, 'tiles': []} for name in ('Annotations', 'Numeric I/O', 'Extra arithmetic', 'Displays')}
    tiles.groups.extend(groups.values())
    add('comment', 'T', {'annotation': True, 'input': [], 'output': [], 'label': 'Comment: Ctrl+right click to edit'}, groups['Annotations'], kind='comment')
    for base, hold in [('pixel', 0), ('pixel_glow', 16)]:
        prop = pixel_properties(base, hold)
        states = prop['states']
        for active, key in enumerate(states):
            img = pixel_image(bool(active), bool(hold))
            tiles.add_tile(key, [img] * 4, dict(prop))
            tiles.state_families[key] = states
            if active:
                tiles.lst_tilekeys_of_groups.remove(key)
            else:
                groups['Displays']['tiles'].append(key)
    for kind, values in [('digit', range(11)), ('operation', range(1,5)), ('weight', (1,2,4,8))]:
        for value in values:
            states = (f'{kind}_{value}_off', f'{kind}_{value}_on')
            label = str(value) if kind != 'operation' else str(value) + ('+', '−', '×', '÷')[value-1]
            for active, key in enumerate(states):
                add(key, label, {'input': [], 'output': [0], 'op': 'source', 'value': value if active else 0,
                                 'states': states, 'label': f'{kind} {value}: Ctrl+right click'}, groups['Numeric I/O'], bool(active), not active)
                tiles.state_families[key] = states
    for key, label in [('display_dec','10'), ('display_bin','01'), ('display_signed','±'), ('display_bin_signed','±01')]:
        tiles.add_tile(key, [indicator_image(key, label, r) for r in range(4)],
                       {'input': [0], 'output': [], 'op': 'word_indicator', 'label': key})
        groups['Numeric I/O']['tiles'].append(key)
    key = 'register_u32'
    tiles.add_tile(key, [indicator_image(key, 'R', r) for r in range(4)], register_properties())
    next(g for g in tiles.groups if g['title'] == 'Sequential')['tiles'].append(key)
    for key, label, op in [('div_safe','÷','div_safe'), ('absdiff','|−|','absdiff'), ('mask_word','EN','mask_word')]:
        add(key, label, {'input': [2,3], 'output': [0], 'op': op}, groups['Extra arithmetic'])
    # Exact three-way wire; unlike a four-way junction it cannot touch an unrelated neighbour.
    prop = {'input':[0,1,3], 'output':[0,1,3], 'path':True, 'label':'path T'}
    images = []
    for r in range(4):
        surf = pg.Surface((16,16), pg.SRCALPHA)
        for p in prop['output']:
            end = ((8,0),(15,8),(8,15),(0,8))[(p+r)%4]
            pg.draw.line(surf, '#98c6cb', (8,8), end, 3)
        images.append(surf)
    tiles.add_tile('path_T', images, prop)
    next(g for g in tiles.groups if g['title']=='Paths')['tiles'].append('path_T')
