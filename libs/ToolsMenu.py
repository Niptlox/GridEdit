import pygame as pg
from libs.ColorSchema import ColorSchema
from moduls.logic.tileset import TileSet


class ToolsMenu:
    def __init__(self, app, rect, color_schema=ColorSchema, tileset: TileSet = None, on_tool_selected=None,
                 vertical=True, columns=4, show_rotations=True):
        self.app = app
        self.rect = pg.Rect(rect)
        self.display = pg.Surface(self.rect.size)
        self.color_schema = color_schema
        self.tileset = tileset
        self.on_tool_selected = on_tool_selected
        self.vertical = vertical
        self.columns = columns
        self.show_rotations = show_rotations

        self.active_cell = None
        self.tiles_start_pos = (10, 10)
        self.tile_side = 48
        self.tiles_space_x = 10
        self.tiles_space_y = 10
        self.scroll_active = True
        self.scroll = [0, 0]
        self.max_height = 0
        self.tools_rect = []
        self.additional_tools = {}
        self.set_active_tool(None)
        self.update_display()

    def get_current_surface(self):
        if self.vertical:
            return self._get_current_surface_vertical()
        return self._get_current_surface_horizontal()

    """def _get_current_surface_horizontal(self):
        surface = pg.Surface(self.rect.size)
        surface.fill(self.color_schema.toolsmenu_bg_color)
        tiles = self.tileset.get_tiles()
        x, y = self.tiles_start_pos
        for i in range(len(tiles)):
            if i == self.active_cell:
                pg.draw.rect(surface, self.color_schema.toolsmenu_active_cell_color,
                             [x - 1, y - 1, self.tile_side + 2, self.tile_side + 2])
            surface.blit(pg.transform.scale(tiles[i][0], (self.tile_side, self.tile_side)), (x, y))
            x += self.tile_side + self.tiles_space_x
        return surface"""

    def _get_current_surface_vertical(self):
        self.tools_rect = []
        surface = pg.Surface(self.rect.size)
        surface.fill(self.color_schema.toolsmenu_bg_color)
        margin = min(10, self.rect.w // 8)
        available = max(1, self.rect.w - 2 * margin)
        columns = min(self.columns, max(1, (available + 4) // 20))
        gap = min(self.tiles_space_x, max(0, (available - columns * 16) // columns))
        side = min(self.tile_side, max(1, (available - (columns - 1) * gap) // columns))
        rotations = range(4) if self.show_rotations else range(1)
        toolbar = self.color_schema.additional_tools_height if self.additional_tools else 0
        groups = self.tileset.groups
        header = 22 + self.tiles_space_y
        height = toolbar + 2 * margin
        for group in groups:
            count = len(group["tiles"]) * len(rotations)
            height += header + ((count + columns - 1) // columns) * (side + self.tiles_space_y)
        self.max_height = max(0, height - self.rect.h)
        self.scroll[1] = max(-self.max_height, min(0, self.scroll[1]))
        y = toolbar + margin + self.scroll[1]
        for group in groups:
            text = self.color_schema.tools_menu_font_1.render(group["title"], True, self.color_schema.tools_menu_font_1_color)
            surface.blit(text, (margin, y + 5))
            y += header
            index = 0
            for key in group["tiles"]:
                for rotation in rotations:
                    tile = (key, rotation)
                    if not self.show_rotations and self.active_cell and self.active_cell[0] == key:
                        tile = self.active_cell
                    row, col = divmod(index, columns)
                    rect = pg.Rect(margin + col * (side + gap), y + row * (side + self.tiles_space_y), side, side)
                    index += 1
                    if rect.bottom <= toolbar or rect.top >= self.rect.h:
                        continue
                    if tile == self.active_cell:
                        pg.draw.rect(surface, self.color_schema.toolsmenu_active_cell_color, rect.inflate(2, 2))
                    surface.blit(pg.transform.scale(self.tileset.get_tile_image(tile), rect.size), rect)
                    self.tools_rect.append((rect, tile))
            y += ((index + columns - 1) // columns) * (side + self.tiles_space_y)
        if self.additional_tools:
            pg.draw.rect(surface, self.color_schema.additional_tools_bg_color,
                         (0, 0, self.rect.w, self.color_schema.additional_tools_height))
            y = 2
            x = 2
            for e in self.additional_tools.values():
                e.rect.x, e.rect.y = x, y
                e.draw(surface)
                x += e.rect.w + 5
        pg.draw.line(surface, "black", (self.rect.w, 0), self.rect.size, 5)
        return surface

    def set_active_tool(self, tool):
        self.active_cell = tool
        if self.on_tool_selected:
            self.on_tool_selected(tool)
        self.update_display()

    def mouse_pos2cell(self, mpos):
        mx, my = mpos[0] - self.rect.x, mpos[1] - self.rect.y
        if self.additional_tools and my < self.color_schema.additional_tools_height:
            return None
        for tool in self.tools_rect:
            if tool[0].collidepoint((mx, my)):
                return tool[1]
        return None

    def pg_event(self, event):
        f = False
        for e in self.additional_tools.values():
            f |= e.pg_event(event)
        if f:
            self.update_display()
            return True
        if event.type != pg.MOUSEBUTTONDOWN:
            return
        over_menu = self.rect.collidepoint(event.pos)
        mods = pg.key.get_mods()
        if event.button == pg.BUTTON_LEFT and over_menu:
            tile = self.mouse_pos2cell(event.pos)
            if tile:
                self.set_active_tool(tile)
            return
        if event.button not in (pg.BUTTON_WHEELUP, pg.BUTTON_WHEELDOWN):
            return
        step = 1 if event.button == pg.BUTTON_WHEELUP else -1
        if self.active_cell:
            key, rotation = self.active_cell
            compact_rotate = not self.show_rotations and self.app.grid.rect.collidepoint(event.pos)
            if mods & pg.KMOD_ALT or (compact_rotate and not mods & (pg.KMOD_CTRL | pg.KMOD_SHIFT)):
                self.set_active_tool((key, (rotation + step) % 4))
                return
            if mods & pg.KMOD_SHIFT:
                keys = self.tileset.lst_tilekeys_of_groups
                if keys:
                    index = keys.index(key) if key in keys else 0
                    self.set_active_tool((keys[(index - step) % len(keys)], rotation))
                return
        if over_menu:
            self.scroll[1] += step * self.color_schema.toolsmenu_vscroll_step
            self.update_display()

    def update_display(self):
        self.display = self.get_current_surface()

    def draw(self, surface):
        surface.blit(self.display, self.rect)
        mpos = pg.mouse.get_pos()
        if self.rect.collidepoint(mpos):
            tool = self.mouse_pos2cell(mpos)
            if tool:
                label = self.tileset.get_properties(tool[0]).get("label", str(tool[0]).replace("_", " "))
                text = self.color_schema.tools_menu_font_labels.render(" " + label + " ", True, "white",
                                                                       (34, 32, 52, 100))
                rect = pg.Rect((mpos[0], mpos[1] - text.get_height() - 2), text.get_size())
                frame_size = 2
                bd_size = frame_size + 1
                pg.draw.rect(surface, "gray",
                             (rect.x - bd_size, rect.y - bd_size, rect.w + 2 * bd_size, rect.h + bd_size * 2))
                pg.draw.rect(surface, "black",
                             (rect.x - frame_size, rect.y - frame_size, rect.w + 2 * frame_size, rect.h + frame_size * 2))
                surface.blit(text, rect)
