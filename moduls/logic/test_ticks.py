from pathlib import Path
import pickle
import unittest

from moduls.logic.chunk_grid import ChunkGrid
from moduls.logic.processing import main
from moduls.logic.tileset import TileSet


class TickTests(unittest.TestCase):
    def setUp(self):
        self.grid = ChunkGrid()
        self.tiles = TileSet()
        self.tiles.load("moduls/logic")

    def place(self, x, y, key, rot=0):
        self.grid[x, y] = (key, rot)

    def tick(self, lamp=(0, 0)):
        main(self.grid, self.tiles, self.fail)
        return self.grid[lamp][0] == "lamp_on"

    def test_delay_preserves_single_tick_pulse(self):
        self.place(0, 0, "lamp_off", 2)
        self.place(0, 1, "delay_2")
        self.place(0, 2, "input_on")
        self.assertFalse(self.tick())
        processor = self.grid._processor
        self.place(0, 2, "input_off")
        self.assertEqual([self.tick() for _ in range(4)], [False, True, False, False])
        self.assertIs(self.grid._processor, processor)

    def test_clock_and_restart_on_load(self):
        self.place(0, 0, "lamp_off", 2)
        self.place(0, 1, "clock_1")
        self.assertEqual([self.tick() for _ in range(3)], [True, False, True])
        self.grid.set_all(pickle.loads(pickle.dumps(self.grid)))
        self.assertTrue(self.tick())

    def test_memory_holds_and_clears(self):
        self.place(0, 0, "lamp_off", 2)
        self.place(0, 1, "memory")
        self.place(0, 2, "input_on")
        self.place(1, 1, "input_on", 3)
        self.assertFalse(self.tick())
        self.place(0, 2, "input_off")
        self.place(1, 1, "input_off", 3)
        self.assertTrue(self.tick())
        self.assertTrue(self.tick())
        self.place(1, 1, "input_on", 3)
        self.assertTrue(self.tick())
        self.assertFalse(self.tick())

    def test_bridge_keeps_crossing_channels_separate(self):
        self.place(0, 0, "bridge_+", 1)
        self.place(-1, 0, "input_on", 1)
        self.place(0, 1, "input_off")
        self.place(0, -1, "lamp_off", 2)
        self.place(1, 0, "lamp_off", 3)
        self.assertFalse(self.tick((0, -1)))
        self.assertEqual(self.grid[1, 0][0], "lamp_on")

    def test_clock_counter_example(self):
        example = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "clock-counter-2bit.lg"
        with example.open("rb") as stream:
            circuit = pickle.load(stream)
        self.grid, self.tiles = circuit["field"], circuit["tileset"]
        for tick in range(1, 19):
            low = self.tick((9, 2))
            high = self.grid[9, 6][0] == "lamp_on"
            self.assertEqual(2 * high + low, max(0, tick // 2 - 1) % 4, f"tick {tick}")

    def test_feedback_through_delay(self):
        self.place(0, 0, "delay_2")
        self.place(0, -1, "path_+")
        self.place(0, -2, "lamp_off", 2)
        self.place(1, -1, "path_L", 2)
        self.place(1, 0, "not", 2)
        self.place(1, 1, "path_L", 3)
        self.place(0, 1, "path_L")
        self.assertEqual([self.tick((0, -2)) for _ in range(6)],
                         [False, False, True, True, False, False])
