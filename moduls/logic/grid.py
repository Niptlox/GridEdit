from libs.ColorSchema import ColorSchema
from libs.GridSurface import Grid as _Grid, get_caption, update_caption
from .chunk_grid import ChunkGrid
from .tileset import TileSet
import pygame as pg


class Grid(_Grid):
    def __init__(self, app, rect, color_schema=ColorSchema, tileset: TileSet = None, show_message=print,
                 command_history=None):
        super(Grid, self).__init__(app, rect, color_schema, tileset, show_message, command_history=command_history)
        self.main_field = self.field = ChunkGrid()
        self.edit_function = None

    def pg_event(self, event):
        cancel_selection = self.highlighting is not None or self.stamp_anchor is not None
        super().pg_event(event)
        if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE and not cancel_selection and self.edit_function:
            self.close_function()

    def get_line_tiles(self):
        row, column = super().get_line_tiles()
        config = self.tileset.line_tiles
        if config and self.app.tools_menu.magic_line_mode and row:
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
