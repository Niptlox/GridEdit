from dataclasses import dataclass
from math import floor, ceil
import pickle
import tkinter.filedialog as fd
import pygame as pg

from libs.ColorSchema import ColorSchema
from libs.ChunkGrid import ChunkGrid, save, load, logger
from libs.TkUI.filedialog import get_file_path
from moduls.logic import processing
from libs.Tileset import TileSet, int_list
from libs.CommandHistory import ch, wrap_cls

VERSION = "v0.2"
BACKWARD_COMPATIBILITY = set()
BACKWARD_COMPATIBILITY.add(VERSION)
FILENAME = "saves/newfile.lg"
CAPTION = ["GridEdit1"]


# logger.setLevel()
def set_filename(new_filename, title=None):
    global FILENAME, CAPTION
    FILENAME = new_filename
    CAPTION = [f"GridEdit '{title or FILENAME}'"]
    update_caption()
    return FILENAME


def update_caption():
    pg.display.set_caption(" ".join(CAPTION))


def get_caption():
    return CAPTION


@dataclass
class Region:
    size: tuple
    tiles: dict  # Occupied cells relative to the upper-left corner.


@wrap_cls
class Grid:
    def __init__(self, app, rect, color_schema=ColorSchema, tileset: TileSet = None, show_message=print,
                 command_history=None):
        self.app = app
        self.rect = pg.Rect(rect)
        self.tile_side = 16
        self.display = pg.Surface(self.rect.size)
        self.color_schema = color_schema
        self.scroll = [0, 0]
        self.zoom_scale = 4
        self.main_field = self.field = ChunkGrid(store_tile_locations=True)
        self.tileset: TileSet = tileset
        self.active_tile = None
        self.line = None  # (pos1, pos2)
        self.scroll_step = 1
        self.zoom_step = 0.25
        self.zoom_min = 0.5
        self.highlighting = None  # (pos1, pos2)
        self.copy_buffer = None
        self.stamp_anchor = None
        self.middle_start = None
        self.panning = False
        self.sprites = {}
        self.tint = None
        self.changes = set()
        self.overlay_font = pg.font.Font(None, 21)
        self.update_display()
        self.history = []
        self.history_iter = -1  # last index( -1, -2, -3...)
        self.show_message = show_message
        self.is_saved = False
        # if FILENAME:
        #     self.open(FILENAME)

    def get_current_surface(self):
        surface = pg.Surface(self.rect.size)
        surface.fill(self.color_schema.grid_bg_color)
        # size with zoom scale
        _tile_side = self.tile_side * self.zoom_scale
        line_offset_x, line_offset_y = (self.scroll[0] % 1) * _tile_side, (self.scroll[1] % 1) * _tile_side
        x = 0
        while x < self.rect.w:
            pg.draw.line(surface, self.color_schema.grid_line_color,
                         (x + line_offset_x, 0), (x + line_offset_x, self.rect.h))
            x += _tile_side
        y = 0
        while y < self.rect.h:
            pg.draw.line(surface, self.color_schema.grid_line_color,
                         (0, y + line_offset_y), (self.rect.w, y + line_offset_y))
            y += _tile_side
        r = self.zoom_scale * 2.1
        pos = self.scroll[0] * _tile_side + 1, self.scroll[1] * _tile_side + 1
        pg.draw.circle(surface, "red", pos, radius=r, width=1)
        self.background = surface.copy()
        self.sprites.clear()
        left, top = floor(-self.scroll[0]), floor(-self.scroll[1])
        width = ceil(self.rect.w / _tile_side) + 1
        height = ceil(self.rect.h / _tile_side) + 1
        for pos, tile in self.field.items_in(left, top, width, height):
            surface.blit(self.sprite(tile), self.cell_origin(pos))
        return surface

    def sprite(self, tile):
        if tile not in self.sprites:
            self.sprites[tile] = self.tileset.get_tile_image(tile, scale=self.zoom_scale)
        return self.sprites[tile]

    def cell_origin(self, pos):
        side = self.tile_side * self.zoom_scale
        return int((self.scroll[0] + pos[0]) * side), int((self.scroll[1] + pos[1]) * side)

    def refresh_simulation(self):
        side = int(self.tile_side * self.zoom_scale)
        bounds = self.display.get_rect()
        for pos in self.changes:
            rect = pg.Rect(self.cell_origin(pos), (side, side))
            if bounds.colliderect(rect):
                self.display.blit(self.background, rect, rect)
                tile = self.field[pos]
                if tile is not None:
                    self.display.blit(self.sprite(tile), rect)
        self.changes.clear()

    def selection_rect(self):
        (x, y), (xx, yy) = self.highlighting
        return pg.Rect(min(x, xx), min(y, yy), abs(x - xx) + 1, abs(y - yy) + 1)

    def pick(self, pos):
        if self.highlighting and self.selection_rect().collidepoint(pos):
            rect = self.selection_rect()
            self.copy_highlight()
            self.app.tools_menu.set_active_tool(None)
            self.stamp_anchor = pos[0] - rect.x, pos[1] - rect.y
            self.highlighting = None
        elif self.field[pos] is not None:
            self.highlighting = None
            self.app.tools_menu.set_active_tool(self.field[pos])

    def set_num_of_active_tile(self, num):
        if num is not None:
            self.active_tile = self.tileset.tiles[num][2]

    def set_tool_tile(self, tile):
        # self.command_history()
        self.active_tile = tile
        self.stamp_anchor = None

    def mouse_pos2tile(self, mpos):
        _tile_side = self.tile_side * self.zoom_scale
        nx, ny = mpos[0] - self.rect.x - self.scroll[0] * _tile_side, mpos[1] - self.rect.y - self.scroll[
            1] * _tile_side
        return int(nx // _tile_side), int(ny // _tile_side)

    def add_zoom_at_pos(self, add_zoom: float, mpos: tuple):
        if self.zoom_scale > self.zoom_min or add_zoom > 0:
            bb = pg.Vector2(self.rect.size) / self.tile_side / self.zoom_scale - \
                 pg.Vector2(self.rect.size) / self.tile_side / (self.zoom_scale + add_zoom)
            self.zoom_scale += add_zoom
            self.scroll[0] -= bb.x * (mpos[0] - self.rect.x) / self.rect.w
            self.scroll[1] -= bb.y * (mpos[1] - self.rect.y) / self.rect.h

    def click_tile(self, pos):
        tile_key, direction = self.field[pos]
        on_click_str = self.tileset.get_properties(tile_key).get("on_click")
        if on_click_str:
            switch = lambda new_tile_key: self.field.__setitem__(pos, (new_tile_key, direction))
            eval(on_click_str, globals(), locals())
            print(self.field[pos])

    @ch.wrap_self
    def set_tile(self, pos, tile, save_history=True):
        if self.field[pos] == tile:
            return
        if save_history:
            self.add_action_history({"type": "replace", "pos": pos, "old": self.field[pos], "new": tile})
        self.field[pos] = tile

    def pg_event(self, event):
        keyboard_mods = pg.key.get_mods()
        if event.type == pg.MOUSEBUTTONDOWN:
            if self.rect.collidepoint(event.pos):
                tile_pos = self.mouse_pos2tile(event.pos)
                if event.button == pg.BUTTON_LEFT:
                    self.highlighting = None
                    if keyboard_mods & pg.KMOD_SHIFT:
                        self.highlighting = [tile_pos, tile_pos]
                        self.stamp_anchor = None
                    elif keyboard_mods & pg.KMOD_CTRL:
                        self.line = [tile_pos, tile_pos]
                        # elif keyboard_mods & pg.KMOD_LALT and self.field[tile_pos]:
                    #     self.set_tile(tile_pos, (self.field[tile_pos][0], (self.field[tile_pos][1] + 1) % 4))
                    elif self.stamp_anchor is not None:
                        self.paste(self.stamp_origin(tile_pos), self.copy_buffer)
                    elif self.active_tile is not None:
                        self.set_tile(tile_pos, self.active_tile)
                elif event.button == pg.BUTTON_MIDDLE:
                    self.middle_start = event.pos
                    self.panning = False
                    return
                elif event.button == pg.BUTTON_RIGHT:
                    if keyboard_mods & pg.KMOD_LALT and self.field[tile_pos]:
                        self.set_tile(tile_pos, (self.field[tile_pos][0], (self.field[tile_pos][1] - 1) % 4))
                    elif keyboard_mods & pg.KMOD_CTRL and self.field[tile_pos]:
                        self.click_tile(tile_pos)
                    else:
                        self.set_tile(tile_pos, None)
                elif event.button == pg.BUTTON_WHEELUP and keyboard_mods & pg.KMOD_CTRL:
                    self.add_zoom_at_pos(self.zoom_step, event.pos)
                elif event.button == pg.BUTTON_WHEELDOWN and keyboard_mods & pg.KMOD_CTRL:
                    self.add_zoom_at_pos(-self.zoom_step, event.pos)
                self.update_display()
        elif event.type == pg.MOUSEMOTION:
            if self.highlighting and event.buttons[0]:
                tile_pos = self.mouse_pos2tile(event.pos)
                self.highlighting[1] = tile_pos
            elif self.line:
                self.line[1] = self.mouse_pos2tile(event.pos)

            if event.buttons[1] and self.middle_start is not None:
                delta = pg.Vector2(event.pos) - self.middle_start
                if self.panning or delta.length_squared() >= 16:
                    movement = event.rel if self.panning else delta
                    self.panning = True
                    side = self.tile_side * self.zoom_scale
                    self.scroll[0] += movement[0] / side
                    self.scroll[1] += movement[1] / side
                    self.update_display()
        elif event.type == pg.MOUSEBUTTONUP:
            if event.button == pg.BUTTON_MIDDLE and self.middle_start is not None:
                if not self.panning and self.rect.collidepoint(event.pos):
                    self.pick(self.mouse_pos2tile(event.pos))
                self.middle_start = None
            if event.button == pg.BUTTON_LEFT and self.line:
                self.set_line()
                self.line = None
        if event.type == pg.KEYDOWN:
            keyboard_mods = event.mod
            if keyboard_mods & pg.KMOD_CTRL:
                if event.key == pg.K_c:
                    self.copy_highlight()
                elif event.key == pg.K_x:
                    self.copy_highlight(dell=True)
                elif event.key == pg.K_v and self.rect.collidepoint(pg.mouse.get_pos()):
                    tile_pos = self.mouse_pos2tile(pg.mouse.get_pos())
                    self.paste(tile_pos, self.copy_buffer)
                elif event.key == pg.K_z and keyboard_mods & pg.KMOD_SHIFT:
                    self.redo()
                elif event.key == pg.K_z:
                    self.undo()
                elif event.key == pg.K_UP:
                    self.zoom_scale += self.zoom_step
                elif event.key == pg.K_DOWN:
                    self.zoom_scale = max(self.zoom_step, self.zoom_scale - self.zoom_step)
            else:
                if event.key == pg.K_ESCAPE:
                    self.highlighting = None
                    self.stamp_anchor = None
                    self.update_display()
                elif event.key == pg.K_UP:
                    self.scroll[1] += self.scroll_step
                elif event.key == pg.K_DOWN:
                    self.scroll[1] -= self.scroll_step
                elif event.key == pg.K_LEFT:
                    self.scroll[0] += self.scroll_step
                elif event.key == pg.K_RIGHT:
                    self.scroll[0] -= self.scroll_step
        if event.type == pg.KEYDOWN:
            if event.key == pg.K_SPACE:
                self.run()
            if (event.key == pg.K_d and event.mod & pg.KMOD_CTRL) or event.key == pg.K_DELETE:
                self.clear()
            if event.key == pg.K_s and event.mod & pg.KMOD_CTRL and keyboard_mods & pg.KMOD_SHIFT:
                self.save(saveas=True)
            elif event.key == pg.K_s and event.mod & pg.KMOD_CTRL:
                self.save(saveas=False)
            if event.key == pg.K_o and event.mod & pg.KMOD_CTRL:
                self.open()
            self.update_display()

    def run(self):
        self.field._view_changes = self.changes
        try:
            return processing.main(self.field, self.tileset, self.show_message, self.app.simulation_backend)
        finally:
            self.field._view_changes = None

    def update_display(self):
        self.display = self.get_current_surface()
        self.changes.clear()

    def get_line_tiles(self):
        row, column = set(), set()
        if self.line and self.active_tile:
            minx, miny, maxx, maxy = min(self.line[0][0], self.line[1][0]), min(self.line[0][1], self.line[1][1]), \
                max(self.line[0][0], self.line[1][0]), max(self.line[0][1], self.line[1][1])
            for ix in range(minx, maxx + 1):
                row.add(((ix, self.line[0][1]), self.active_tile))
            for iy in range(miny, maxy + 1):
                column.add(((self.line[1][0], iy), self.active_tile))
        return row, column

    def draw_line(self, surface: pg.Surface):
        if self.line and self.active_tile:
            _tile_side = self.tile_side * self.zoom_scale
            row, column = self.get_line_tiles()
            for tpos, tile in row | column:
                img = self.tileset.get_tile_image(tile, scale=self.zoom_scale)
                surface.blit(img, ((self.scroll[0] + tpos[0]) * _tile_side, (self.scroll[1] + tpos[1]) * _tile_side))

    def set_line(self, save_history=True):
        row, column = self.get_line_tiles()
        self.set_from_dict({tpos: tile for tpos, tile in row | column}, save_history=save_history)
        self.line = None
        self.update_display()

    def draw(self, surface):
        surface.blit(self.display, self.rect)
        viewport = self.rect.clip(surface.get_rect())
        if not viewport:
            return
        canvas = surface.subsurface(viewport)
        self.draw_line(canvas)
        mouse = pg.mouse.get_pos()
        if self.highlighting:
            self.draw_frame(canvas, self.selection_rect(), "#64c9ff")
        if self.rect.collidepoint(mouse):
            if self.stamp_anchor is not None:
                origin = self.stamp_origin(self.mouse_pos2tile(mouse))
                self.draw_frame(canvas, pg.Rect(origin, self.copy_buffer.size), "#79e1a4")
            elif self.active_tile:
                surface.blit(self.tileset.get_tile_image(self.active_tile, scale=2), mouse)

    def draw_frame(self, canvas, area, color):
        side = self.tile_side * self.zoom_scale
        rect = pg.Rect(self.cell_origin(area.topleft), (area.w * side, area.h * side))
        visible = rect.clip(canvas.get_rect())
        if not visible:
            return
        if self.tint is None or self.tint.get_size() != visible.size or self.tint_color != color:
            self.tint = pg.Surface(visible.size, pg.SRCALPHA)
            self.tint.fill((*pg.Color(color)[:3], 28))
            self.tint_color = color
        canvas.blit(self.tint, visible)
        pg.draw.rect(canvas, color, rect, 2)
        for corner in (rect.topleft, rect.topright, rect.bottomleft, rect.bottomright):
            pg.draw.rect(canvas, color, (corner[0]-2, corner[1]-2, 5, 5))
        label = self.overlay_font.render(f"{area.w} × {area.h}", True, "white", "#243446")
        canvas.blit(label, (visible.left + 3, max(0, visible.top - label.get_height())))

    def stamp_origin(self, pos):
        return pos[0] - self.stamp_anchor[0], pos[1] - self.stamp_anchor[1]

    def clear(self, save_history=True):
        if self.highlighting:
            area = self.selection_rect()
            self.set_from_dict({pos: None for pos, _ in self.field.items_in(*area)}, save_history)

    def copy_highlight(self, dell=False, save_history=True):
        if self.highlighting:
            area = self.selection_rect()
            tiles = {(x - area.x, y - area.y): tile
                     for (x, y), tile in self.field.items_in(*area)}
            self.copy_buffer = Region(area.size, tiles)
            if dell:
                self.clear(save_history)

    def paste(self, pos, buffer, save_history=True):
        if not buffer:
            return
        if isinstance(buffer, Region):
            x, y = pos
            new = {p: None for p, _ in self.field.items_in(x, y, *buffer.size)}
            new.update({(x + dx, y + dy): tile for (dx, dy), tile in buffer.tiles.items()})
        else:
            new = {(pos[0]+dx, pos[1]+dy): tile for dy, row in enumerate(buffer)
                   for dx, tile in enumerate(row)}
        self.set_from_dict(new, save_history)

    def add_action_history(self, action: dict):
        self.set_is_saved(False)
        action["field"] = self.field
        if self.history_iter < -1:
            del self.history[self.history_iter + 1:]
            self.history_iter = -1
        self.history.append(action)

    def undo(self):
        if not self.history or self.history_iter < -len(self.history):
            return
        self.set_is_saved(False)
        action = self.history[self.history_iter]
        _field = self.field
        self.field = action.get("field", self.field)
        self.history_iter -= 1
        if action["type"] == "replace":
            self.set_tile(action["pos"], action["old"], save_history=False)
        elif action["type"] == "replace_group":
            self.paste(action["pos"], action["old"], save_history=False)
        elif action["type"] == "replace_group_d":
            self.set_from_dict(action["old"], save_history=False)
        self.field = _field

    def redo(self):
        if not self.history or self.history_iter == -1:
            return
        self.history_iter += 1
        self.set_is_saved(False)
        action = self.history[self.history_iter]
        _field = self.field
        self.field = action.get("field", self.field)
        if action["type"] == "replace":
            self.set_tile(action["pos"], action["new"], save_history=False)
        elif action["type"] == "replace_group":
            self.paste(action["pos"], action["new"], save_history=False)
        elif action["type"] == "replace_group_d":
            self.set_from_dict(action["new"], save_history=False)
        self.field = _field

    def set_from_dict(self, new, save_history=True):
        old = {}
        for pos, tile in new.items():
            previous = self.field[pos]
            if previous != tile:
                old[pos] = previous
                self.field[pos] = tile
        if save_history and old:
            self.add_action_history({"type": "replace_group_d", "old": old,
                                     "new": {pos: new[pos] for pos in old}})

    def open(self, directory=None, as_example=False):
        if directory is None:
            directory = get_file_path(defaultextension=self.tileset.file_extension,
                                      filetypes=(("", "*" + self.tileset.file_extension),),
                                      title="Открыть файл", initialdir="./saves/", saveas=False)
        if directory:
            try:
                with open(directory, "rb") as f:
                    data = pickle.load(f)
                    if data.get("version") in BACKWARD_COMPATIBILITY:
                        self.main_field.set_all(data["field"])
                        self.tileset.set_all(data["tileset"])
                        self.field = self.main_field
                    else:
                        self.main_field.set_all(data)
                        self.field = self.main_field
                self.highlighting = self.stamp_anchor = self.copy_buffer = None
                self.history.clear()
                self.history_iter = -1
                if as_example:
                    set_filename("", title=directory.stem)
                else:
                    set_filename(directory)
                self.show_message(f"Opened: {directory.name if as_example else directory}")
                self.set_is_saved(True)
                return True
            except Exception as exc:
                self.show_message(f"Error open file: {exc}")

    def save(self, saveas=False):
        global FILENAME
        if not FILENAME or saveas:
            directory = get_file_path(defaultextension=self.tileset.file_extension, initialfile=FILENAME,
                                      filetypes=(("", "*" + self.tileset.file_extension),),
                                      title="Сохранить файл", initialdir="./saves/", saveas=True)
            if directory:
                set_filename(directory)
        if FILENAME:
            try:
                with open(FILENAME, "wb") as f:
                    data = {"version": VERSION, "field": self.main_field, "tileset": self.tileset}
                    pickle.dump(data, file=f)
                self.show_message(f"Saved: {FILENAME}")
                self.set_is_saved(True)
            except Exception as exc:
                self.show_message(f"Error save file: {exc}")

    def set_is_saved(self, is_saved: bool):
        self.is_saved = is_saved
        t = "*not saved"
        if is_saved:
            if t in CAPTION:
                CAPTION.remove(t)
        else:
            if t not in CAPTION:
                CAPTION.append(t)
        update_caption()

# gr = Grid("", (1,1,2,2))
# gr = Grid("", (1,1,2,2))
# gr = Grid("", (1,1,2,2))
# gr = Grid("", (1,1,2,2))
# gr.set_tile((0,0), ("",1))