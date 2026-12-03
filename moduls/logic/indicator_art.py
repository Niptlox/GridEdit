"""Native pixel-art indicator textures; the rasterizer needs no font or GUI."""
from functools import lru_cache

GLYPHS = {
    '0': ('111','101','101','101','111'), '1': ('010','110','010','010','111'),
    '2': ('111','001','111','100','111'), '3': ('111','001','111','001','111'),
    '4': ('101','101','111','001','001'), '5': ('111','100','111','001','111'),
    '6': ('111','100','111','101','111'), '7': ('111','001','010','010','010'),
    '8': ('111','101','111','101','111'), '9': ('111','101','111','001','111'),
    '-': ('000','000','111','000','000'), '±': ('010','111','010','000','111'),
    'R': ('110','101','110','101','101'), '…': ('000','000','000','000','101'),
}
# Two-column digits are deliberately distinct even at the native 16px scale.
BINARY = {**GLYPHS, '0': ('11','10','10','10','11'), '1': ('01','01','01','01','01')}


class Raster:
    def __init__(self, side):
        self.side = side
        self.data = bytearray(side * side * 4)

    def rect(self, color, x, y, w, h):
        rgba = bytes.fromhex(color.lstrip('#') + 'ff')
        for yy in range(max(y, 0), min(y+h, self.side)):
            a, b = max(x, 0), min(x+w, self.side)
            if b > a:
                start = (yy*self.side+a)*4
                self.data[start:start+(b-a)*4] = rgba*(b-a)

    def tile_rect(self, color, x, y, w, h):
        s = self.side / 16
        a, b, c, d = (round(v*s) for v in (x,y,x+w,y+h))
        self.rect(color, a,b,c-a,d-b)


def _width(text, glyphs):
    return sum(len(glyphs[c][0])+1 for c in text)-1


def text_layout(text, width, height, binary=False):
    """Choose the largest crisp integer glyph scale; wrap, then mark truncation."""
    glyphs = BINARY if binary else GLYPHS
    if not text:
        return [], 1
    single = min(height//5, width//_width(text, glyphs))
    if single >= 1:
        return [text], single
    for scale in range(max(1, height//5), 0, -1):
        lines, line = [], ''
        for ch in text:
            if line and _width(line+ch, glyphs)*scale > width:
                lines.append(line)
                line = ''
            line += ch
        if line:
            lines.append(line)
        if lines and all(_width(row,glyphs)*scale <= width for row in lines) and (6*len(lines)-1)*scale <= height:
            return lines, scale
    if height >= 5 and width >= 3:
        tail = '…'
        for ch in reversed(text):
            if _width('…'+ch+tail[1:],glyphs) > width:
                break
            tail = '…'+ch+tail[1:]
        return [tail], 1
    return [], 1


@lru_cache(maxsize=128)
def indicator_rgba(base, label, rotation=0, side=16):
    r = Raster(side)
    register = base == 'register_u32'
    binary = 'bin' in base
    rim = '#e9c46a' if register else '#94d9af' if binary else '#8ebddc'
    ink = '#ffe49b' if register else '#a5f48b' if binary else '#b5e7ff'
    draw = r.tile_rect
    # Reuse the original tiles' gray outline and bright green signal pins.
    for port in ((0, 1, 2) if register else (0,)):
        p = (port+rotation)%4
        pin = ((6,0,4,3),(13,6,3,4),(6,13,4,3),(0,6,3,4))[p]
        draw('#c5b47a' if register and port == 1 else '#93d84a', *pin)
    draw('#222735', 1,2,14,12)
    draw('#a6adb9', 2,1,12,14)
    draw('#a6adb9', 1,2,14,12)
    draw('#3d4855', 2,2,12,12)
    draw(rim, 2,2,12,1)
    draw('#17252d', 2,4,12,9)
    draw('#101b25', 2,4,12,1)
    draw(rim, 2,13,12,1)
    if register:
        draw('#e9c46a', 2,13,3,1)
        draw('#856b3c', 6,13,8,1)
    if base.endswith('signed'):
        draw('#f0c67a', 2,2,3,1)
    # Four binary digits fit on one line even at 1x; large words fit when zoomed.
    x0,x1 = round(side*2/16), round(side*14/16)
    y0,y1 = round(side*4/16), round(side*13/16)
    narrow = binary and x1-x0 < 15
    glyphs = BINARY if narrow else GLYPHS
    lines, s = text_layout(label, x1-x0, y1-y0, narrow)
    y = y0 + ((y1-y0)-(len(lines)*6-1)*s)//2
    for line in lines:
        x = x0 + ((x1-x0)-_width(line,glyphs)*s)//2
        for ch in line:
            glyph = glyphs[ch]
            for dy,row in enumerate(glyph):
                for dx,p in enumerate(row):
                    if p == '1': r.rect(ink,x+dx*s,y+dy*s,s,s)
            x += (len(glyph[0])+1)*s
        y += 6*s
    return bytes(r.data)


def pixel_rgba(active=False, glow=False):
    r = Raster(16)
    r.rect('#202831',0,0,16,16)
    r.rect('#303b46',2,2,12,12)
    r.rect('#101923',3,3,10,10)
    r.rect('#b5e85d' if active and not glow else '#69e1e0' if active else '#394a38' if not glow else '#344b50',4,4,8,8)
    r.rect('#edffa6' if active and not glow else '#d2fffa' if active else '#465744' if not glow else '#415a60',4,4,8,1)
    r.rect('#7dab3b' if active and not glow else '#389eac' if active else '#26372d',4,11,8,1)
    return bytes(r.data)


def surface_from_rgba(data, side):
    import pygame as pg
    return pg.image.fromstring(data, (side,side), 'RGBA')


def indicator_image(base, label, rotation=0, side=16):
    return surface_from_rgba(indicator_rgba(base,label,rotation,side),side)
