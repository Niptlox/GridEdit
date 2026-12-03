from configparser import ConfigParser
from pathlib import Path
import sys

import pygame as pg

from libs.ColorSchema import ColorSchema
from libs.CommandHistory import CommandHistory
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
        self.tileset.load("moduls/logic")
        self.color_schema = ColorSchema
        th = self.palette_width()
        self.info_message = InfoMessage(self.rect.size)
        self.grid = Grid(self, (th, 0, self.rect.w - th, self.rect.h), self.color_schema, self.tileset,
                         show_message=self.info_message.new, command_history=self.command_history)
        self.tools_menu = ToolsMenu(self, (0, 0, th, self.rect.h), self.color_schema, self.tileset,
                                    on_tool_selected=self.grid.set_tool_tile, columns=self.columns,
                                    show_rotations=self.show_rotations)
        self.ui_elements = [self.grid, self.tools_menu, self.info_message]

    def palette_width(self):
        return min(10 + 58 * self.columns, max(1, self.rect.w * 2 // 5))

    def pg_event(self, event):
        if event.type in (pg.VIDEORESIZE, pg.WINDOWSIZECHANGED):
            self.screen = pg.display.get_surface()
            self.window_size = self.screen.get_size()
            if self.window_size != self.rect.size:
                self.rect.size = self.window_size
                width = self.palette_width()
                self.tools_menu.rect.size = width, self.rect.h
                self.grid.rect.update(width, 0, self.rect.w - width, self.rect.h)
                self.grid.update_display()
                self.tools_menu.update_display()
                self.info_message.screen_size = self.window_size
                self.info_message.update_rect()
            return
        [el.pg_event(event) for el in self.ui_elements]

    def update(self):
        [el.draw(self.screen) for el in self.ui_elements]
        pg.display.flip()


if __name__ == '__main__':
    app = GridEditApp()
    app.main()
