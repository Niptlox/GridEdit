from libs.ColorSchema import ColorSchema
from libs.GridSurface import Grid as _Grid, get_caption, update_caption
from .chunk_grid import ChunkGrid
from .tileset import TileSet
import pygame as pg
from .annotations import is_comment, comment_text, rectangles, wrap_text
from .editor_blocks import key_info, display_base, pixel_base



class Grid(_Grid):
    def __init__(self, app, rect, color_schema=ColorSchema, tileset: TileSet = None, show_message=print,
                 command_history=None):
        self._comment_cache = None
        self._comment_fonts = {}
        super(Grid, self).__init__(app, rect, color_schema, tileset, show_message, command_history=command_history)
        self.main_field = self.field = ChunkGrid()
        self.edit_function = None

    def pick(self, pos):
        tile = self.field[pos]
        if tile and not (self.highlighting and self.selection_rect().collidepoint(pos)):
            if is_comment(tile[0]) or display_base(tile[0]) or pixel_base(tile[0]):
                self.highlighting = None
                self.app.tools_menu.set_active_tool(('comment' if is_comment(tile[0]) else display_base(tile[0]) or pixel_base(tile[0]), tile[1]))
                return
        super().pick(pos)

    def comment_regions(self):
        revision = getattr(self.field, 'comment_revision', 0)
        if self._comment_cache is None or self._comment_cache[:2] != (self.field, revision):
            regions = []
            for area in rectangles(self.field):
                text = '\n'.join(comment_text(tile[0]) for pos, tile in self.field.items_in(*area)
                                 if comment_text(tile[0]))
                regions.append((pg.Rect(area), text))
            self._comment_cache = (self.field, revision, regions)
        return self._comment_cache[2]

    def get_current_surface(self):
        surface = super().get_current_surface()
        side = self.tile_side * self.zoom_scale
        size = max(7, round(side * .46))
        if size not in self._comment_fonts:
            if len(self._comment_fonts) >= 32:
                self._comment_fonts.clear()
            self._comment_fonts[size] = pg.font.SysFont('dejavusans,arial', size)
        font = self._comment_fonts[size]
        for area, text in self.comment_regions():
            x, y = self.cell_origin(area.topleft)
            right, bottom = self.cell_origin((area.right, area.bottom))
            rect = pg.Rect(x,y,right-x,bottom-y)
            if not rect.colliderect(surface.get_rect()):
                continue
            pg.draw.rect(surface, '#303b46', rect)
            pg.draw.rect(surface, '#c7a769', rect, 1)
            pad = max(2, round(side*.13))
            inner = rect.inflate(-2*pad,-2*pad)
            if inner.w <= 0 or inner.h <= 0:
                continue
            clip = surface.get_clip()
            surface.set_clip(inner.clip(clip))
            y = inner.y
            for line in wrap_text(text or 'T', font, inner.w):
                if y + font.get_height() > inner.bottom:
                    break
                surface.blit(font.render(line, True, '#f2e5c7'), (inner.x,y))
                y += font.get_linesize()
            surface.set_clip(clip)
        return surface

    def sprite(self, tile):
        if display_base(tile[0]):
            # A counter can visit millions of words: never retain every rendered value.
            return self.tileset.get_tile_image(tile, scale=self.zoom_scale)
        if is_comment(tile[0]):
            tile = ('comment', 0)
        return super().sprite(tile)

    def edit_comment(self, pos):
        import tkinter as tk
        from tkinter import ttk
        for area, text in self.comment_regions():
            if not area.collidepoint(pos):
                continue
            root = tk.Tk()
            root.title('Комментарий')
            box = tk.Text(root, width=55, height=10, wrap='word')
            box.pack(padx=10,pady=10)
            box.insert('1.0', text)
            box.focus_set()
            def apply():
                new = {p: ('comment',0) for p, _ in self.field.items_in(*area)}
                value = box.get('1.0','end-1c')
                new[area.topleft] = ('comment:'+value if value else 'comment',0)
                self.set_from_dict(new)
                root.destroy()
                self.update_display()
            ttk.Button(root, text='Сохранить', command=apply).pack(pady=(0,10))
            root.bind('<Escape>', lambda e: root.destroy())
            root.mainloop()
            return

    def click_tile(self, pos):
        key, rotation = self.field[pos]
        if is_comment(key):
            self.edit_comment(pos)
            return
        info = key_info(key)
        if info:
            kind, value, active = info
            changes = {pos: (f'{kind}_{value}_{"off" if active and kind=="weight" else "on"}', rotation)}
            if kind != 'weight':
                # A row is a radio group; perpendicular rows stay independent.
                dx,dy = (1,0) if rotation%2==0 else (0,1)
                for direction in (-1,1):
                    x,y = pos
                    while True:
                        x,y=x+direction*dx,y+direction*dy
                        tile=self.field[x,y]
                        other=key_info(tile[0]) if tile and tile[1]==rotation else None
                        if not other or other[0]!=kind:
                            break
                        changes[x,y]=(f'{kind}_{other[1]}_off',rotation)
            self.set_from_dict(changes)
            return
        super().click_tile(pos)

    def pg_event(self, event):
        if event.type == pg.MOUSEBUTTONDOWN and self.rect.collidepoint(event.pos):
            pos = self.mouse_pos2tile(event.pos)
            tile = self.field[pos]
            mods = pg.key.get_mods()
            if tile and event.button == pg.BUTTON_LEFT and not mods & pg.KMOD_SHIFT and (
                (key_info(tile[0]) and (self.active_tile is None or mods & pg.KMOD_CTRL)) or
                (mods & pg.KMOD_CTRL and tile[0] in ('input_on','input_off')) or
                (mods & pg.KMOD_CTRL and is_comment(tile[0]))):
                self.click_tile(pos)
                self.update_display()
                return
            if event.button == pg.BUTTON_LEFT and self.active_tile and (is_comment(self.active_tile[0]) or pixel_base(self.active_tile[0])) and self.highlighting:
                area = self.selection_rect()
                # Shift-drag, then click inside the selection to fill empty cells.
                if not mods and area.collidepoint(pos):
                    fill = ('comment', 0) if is_comment(self.active_tile[0]) else (pixel_base(self.active_tile[0]), self.active_tile[1])
                    self.set_from_dict({(x,y): fill for y in range(area.top,area.bottom)
                                        for x in range(area.left,area.right) if self.field[x,y] is None})
                    self.highlighting = None
                    self.update_display()
                    return
        cancel_selection = self.highlighting is not None or self.stamp_anchor is not None
        super().pg_event(event)
        if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE and not cancel_selection and self.edit_function:
            self.close_function()

    def get_line_tiles(self):
        row, column = super().get_line_tiles()
        config = self.tileset.line_tiles
        if config and self.app.tools_menu.magic_line_mode and row and self.active_tile and self.tileset.get_properties(self.active_tile[0]).get("path"):
            joint, _ = (row & column).pop()
            bridge = config["bridge"]
            straight = config["straight"]
            bridges = {(bridge, rotation) for rotation in range(4)}
            vertical = bridges | {(straight, 0), (straight, 2)}
            horizontal = bridges | {(straight, 1), (straight, 3)}
            row = {(pos, (config["junction"], 0) if pos == joint else
                    (bridge, pos[1] % 2 * 2 + 1) if self.field[pos] in vertical else (key, 1))
                   for pos, (key, _) in row}
            column = {(pos, (bridge, pos[0] % 2 * 2) if self.field[pos] in horizontal else (key, 0))
                      for pos, (key, _) in column if pos != joint}
        return row, column

    def open_function(self, f):
        if self.edit_function:
            self.close_function()
        self.highlighting = self.line = self.stamp_anchor = None
        self.field = f["field"]
        self.edit_function = f
        caption = get_caption()
        caption[1:] = [f'({f["name"]})'] + caption[1:]
        update_caption()
        self.update_display()

    def close_function(self):
        self.field = self.main_field
        self.edit_function = None
        self.update_display()
        if len(get_caption()) > 1:
            get_caption().pop(1)
            update_caption()
