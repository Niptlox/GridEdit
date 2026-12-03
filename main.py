from configparser import ConfigParser
from pathlib import Path
import sys

import pygame as pg

from libs.ColorSchema import ColorSchema
from libs.CommandHistory import CommandHistory
from libs.SimulationBar import SimulationBar
from libs.ExamplesMenu import ExamplesMenu
from libs.PgUI import App
from libs.PgUI.InfoMessage import InfoMessage
# from libs.ToolsMenu import ToolsMenu

from moduls.logic.grid import Grid
from moduls.logic.tileset import TileSet
from moduls.logic.tools_menu import ToolsMenu

pg.init()
SETTINGS_DIR = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent


class GridEditApp(App.App):
    def __init__(self, settings_file=SETTINGS_DIR / "settings.ini"):
        settings = ConfigParser()
        settings.read(settings_file, encoding="utf-8")
        self.simulation_backend = settings.get("simulation", "backend", fallback="auto")
        self.columns = max(1, settings.getint("palette", "columns", fallback=8))
        self.show_rotations = settings.getboolean("palette", "show_rotations", fallback=False)
        desktop = pg.display.get_desktop_sizes()[0]
        size = (min(1600, desktop[0] * 9 // 10), min(900, desktop[1] * 9 // 10))
        screen = pg.display.set_mode(size, pg.RESIZABLE)
        pg.display.set_caption(f"GridEdit")
        pg.display.set_icon(pg.image.load("icon.png"))
        super(GridEditApp, self).__init__(screen)
        self.command_history = CommandHistory()
        self.tileset = TileSet()
        self.tileset.load(settings.get("simulation", "tileset", fallback="moduls/logic"))
        self.color_schema = ColorSchema
        self.playback = SimulationBar(self, settings.getint("simulation", "tick_ms", fallback=200))
        height = max(1, self.rect.h - self.playback.height)
        th = self.palette_width()
        self.info_message = InfoMessage((self.rect.w, height))
        self.grid = Grid(self, (th, 0, self.rect.w - th, height), self.color_schema, self.tileset,
                         show_message=self.info_message.new, command_history=self.command_history)
        self.tools_menu = ToolsMenu(self, (0, 0, th, height), self.color_schema, self.tileset,
                                    on_tool_selected=self.grid.set_tool_tile, columns=self.columns,
                                    show_rotations=self.show_rotations)
        sample_dir = Path(__file__).resolve().parent / "examples"
        self.examples = ExamplesMenu(sample_dir, self.open_example)
        self.ui_elements = [self.grid, self.tools_menu, self.info_message]

    def open_example(self, path):
        if self.grid.open(path, as_example=True):
            self.playback.active = False
            self.grid.edit_function = None
            self.grid.highlighting = self.grid.line = None
            self.grid.history.clear()
            self.grid.history_iter = -1
            self.grid.active_tile = None
            self.tools_menu.set_active_tool(None)
            positions = [p for group in self.grid.field.tile_locations.values() for p in group]
            self.grid.scroll = [0, 0]
            if positions:
                xs, ys = zip(*positions)
                cols = max(xs) - min(xs) + 1
                rows = max(ys) - min(ys) + 1
                size = min(self.grid.rect.w / (cols + 1), self.grid.rect.h / (rows + 1))
                self.grid.zoom_scale = max(self.grid.zoom_min, min(4, int(size) / self.grid.tile_side))
                side = self.grid.zoom_scale * self.grid.tile_side
                self.grid.scroll = [(self.grid.rect.w / side - cols) / 2 - min(xs),
                                    (self.grid.rect.h / side - rows) / 2 - min(ys)]
            self.grid.update_display()

    def palette_width(self):
        return min(10 + 58 * self.columns, max(1, self.rect.w * 2 // 5))

    def pg_event(self, event):
        if event.type in (pg.VIDEORESIZE, pg.WINDOWSIZECHANGED):
            self.screen = pg.display.get_surface()
            self.window_size = self.screen.get_size()
            if self.window_size != self.rect.size:
                self.rect.size = self.window_size
                width = self.palette_width()
                height = max(1, self.rect.h - self.playback.height)
                self.tools_menu.rect.size = width, height
                self.grid.rect.update(width, 0, self.rect.w - width, height)
                self.grid.update_display()
                self.tools_menu.update_display()
                self.info_message.screen_size = self.rect.w, height
                self.info_message.update_rect()
            return
        if self.examples.visible:
            self.examples.pg_event(event, self.rect)
            if not self.examples.visible and self.playback.active:
                self.playback.next_tick = self.playback.rate_since = pg.time.get_ticks()
                self.playback.rate_count = 0
            return
        if self.playback.pg_event(event):
            return
        [el.pg_event(event) for el in self.ui_elements]

    def update(self):
        if not self.examples.visible:
            self.playback.advance(pg.time.get_ticks())
        [el.draw(self.screen) for el in self.ui_elements]
        self.playback.draw(self.screen)
        if self.examples.visible:
            self.examples.draw(self.screen)
        pg.display.flip()


if __name__ == '__main__':
    app = GridEditApp()
    app.main()
