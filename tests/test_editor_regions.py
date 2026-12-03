import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pygame as pg

from moduls.logic.grid import Grid
from moduls.logic.tileset import TileSet


class EditorRegions(unittest.TestCase):
    def setUp(self):
        pg.font.init()
        pg.display.init()
        tiles = TileSet()
        tiles.load("moduls/logic")
        app = SimpleNamespace(tools_menu=Mock(), simulation_backend="python")
        self.grid = Grid(app, (0, 0, 160, 120), tileset=tiles)
        app.tools_menu.set_active_tool.side_effect = self.grid.set_tool_tile
        self.grid.zoom_scale = 1
        self.grid.update_display()

    def middle(self, kind, pos):
        self.grid.pg_event(pg.event.Event(kind, button=2, pos=pos))

    def test_middle_click_preserves_rotation_and_drag_only_pans(self):
        grid = self.grid
        grid.field[1, 1] = "diod", 3
        self.middle(pg.MOUSEBUTTONDOWN, (20, 20))
        self.middle(pg.MOUSEBUTTONUP, (20, 20))
        self.assertEqual(grid.active_tile, ("diod", 3))
        self.middle(pg.MOUSEBUTTONDOWN, (20, 20))
        grid.pg_event(pg.event.Event(pg.MOUSEMOTION, pos=(36, 20), rel=(16, 0), buttons=(0, 1, 0)))
        self.middle(pg.MOUSEBUTTONUP, (36, 20))
        self.assertEqual(grid.scroll, [1, 0])
        self.assertEqual(grid.app.tools_menu.set_active_tool.call_count, 1)

    def test_reverse_selection_stamp_holes_and_undo(self):
        grid = self.grid
        grid.field[1, 1] = "clock_1", 0
        grid.field[4, 2] = "memory", 2
        grid.field[5, 2] = "diod", 1
        grid.highlighting = [(2, 2), (1, 1)]
        self.middle(pg.MOUSEBUTTONDOWN, (34, 34))
        self.middle(pg.MOUSEBUTTONUP, (34, 34))
        self.assertEqual(grid.stamp_anchor, (1, 1))
        with patch("pygame.key.get_mods", return_value=0):
            grid.pg_event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=(81, 49), button=1))
        self.assertEqual(grid.field[4, 2], ("clock_1", 0))
        self.assertIsNone(grid.field[5, 2])
        self.assertEqual(len(grid.history), 1)
        grid.undo()
        self.assertEqual(grid.field[5, 2], ("diod", 1))
        grid.redo()
        self.assertIsNone(grid.field[5, 2])

    def test_sparse_copy_does_not_allocate_distant_empty_chunks(self):
        grid = self.grid
        grid.field[-5, -5] = "diod", 1
        grid.highlighting = [(-100000, -100000), (100000, 100000)]
        grid.copy_highlight()
        self.assertEqual(grid.copy_buffer.size, (200001, 200001))
        self.assertEqual(len(grid.field.chunks_field), 1)
        self.assertFalse(grid.history)
        grid.paste((1000000, 1000000), grid.copy_buffer)
        self.assertEqual(len(grid.field.chunks_field), 2)

    def test_incremental_display_matches_full_render(self):
        grid = self.grid
        grid.field[0, 1] = "clock_1", 0
        grid.field[0, 0] = "lamp_off", 2
        grid.update_display()
        for _ in range(3):
            self.assertTrue(grid.run())
            grid.refresh_simulation()
            incremental = pg.image.tostring(grid.display, "RGB")
            grid.update_display()
            self.assertEqual(incremental, pg.image.tostring(grid.display, "RGB"))

    def test_numeric_and_pixel_sprite_rendering(self):
        grid = self.grid
        for x, key in enumerate(('display_dec:0', 'display_signed:4294967295',
                                 'display_bin:15', 'display_bin_signed:4294967295')):
            grid.field[x, 0] = key, 0
        grid.field[0, 1] = 'input_on', 2
        grid.field[-1, 2] = 'input_on', 1
        grid.field[0, 2] = 'pixel_off', 0
        grid.field[1, 2] = 'pixel_off', 0
        grid.update_display()
        self.assertTrue(grid.run())
        grid.refresh_simulation()
        incremental = pg.image.tostring(grid.display, 'RGB')
        self.assertEqual(grid.field[0, 2][0], 'pixel_on')
        self.assertEqual(grid.field[1, 2][0], 'pixel_off')
        grid.update_display()
        self.assertEqual(incremental, pg.image.tostring(grid.display, 'RGB'))

    def test_register_sprite_and_runtime_pick(self):
        grid = self.grid
        grid.field[1,1] = 'register_u32', 0
        grid.field[1,2] = 'digit_7_on', 0
        grid.field[2,1] = 'input_on', 3
        grid.field[1,0] = 'display_dec', 2
        grid.update_display()
        for _ in range(2):
            self.assertTrue(grid.run())
            grid.refresh_simulation()
        self.assertEqual(grid.field[1,1], ('register_u32:7',0))
        self.assertEqual(grid.field[1,0], ('display_dec:7',2))
        incremental = pg.image.tostring(grid.display, 'RGB')
        grid.update_display()
        self.assertEqual(incremental, pg.image.tostring(grid.display, 'RGB'))
        grid.pick((1,1))
        self.assertEqual(grid.active_tile, ('register_u32',0))
        for rot in range(4):
            for side in (0.5,1,4):
                image = grid.tileset.get_tile_image(('register_u32:4294967295',rot),side)
                self.assertEqual(image.get_size(), (round(16*side),)*2)

    def test_pixel_selection_fill_undo_and_pick(self):
        grid = self.grid
        grid.set_tool_tile(('pixel_off', 0))
        grid.field[2, 2] = 'diod', 0
        grid.highlighting = [(1, 1), (3, 3)]
        with patch('pygame.key.get_mods', return_value=0):
            grid.pg_event(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=(20, 20)))
        self.assertEqual(grid.field[2, 2], ('diod', 0))
        self.assertEqual(len(grid.field.get_poss_of_tile('pixel_off')), 8)
        grid.undo()
        self.assertEqual(len(grid.field.get_poss_of_tile('pixel_off')), 0)
        grid.field[1, 1] = 'pixel_on', 2
        grid.pick((1, 1))
        self.assertEqual(grid.active_tile, ('pixel_off', 2))
