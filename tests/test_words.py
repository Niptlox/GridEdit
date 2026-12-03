from importlib.util import find_spec
import unittest

from moduls.logic.chunk_grid import ChunkGrid
from moduls.logic.processing import Processor
from moduls.logic.tileset import TileSet


class WordTests(unittest.TestCase):
    def setUp(self):
        self.tiles = TileSet()
        self.tiles.load("moduls/logic")

    def backends(self):
        return ("python", "auto") if find_spec("wasmtime") else ("python",)

    def test_each_packed_value_controls_lamp_and_unpacks(self):
        for mode in self.backends():
            grid = ChunkGrid()
            grid[0, 0] = "packer3to1", 0
            grid[1, 0] = "path_+", 0
            grid[1, -1] = "lamp_off", 2
            grid[2, 0] = "unpacker1to3", 0
            lamps = [(2, -1), (3, 0), (2, 1)]
            for pos, rotation in zip(lamps, (2, 3, 0)):
                grid[pos] = "lamp_off", rotation
            switches = [((0, -1), 2), ((-1, 0), 1), ((0, 1), 0)]
            for pos, rotation in switches:
                grid[pos] = "input_off", rotation
            processor = Processor(grid, self.tiles, mode)
            self.assertEqual(processor.backend, "Python" if mode == "python" else "Wasm")
            for word in range(8):
                for i, (pos, rotation) in enumerate(switches):
                    grid[pos] = ("input_on" if word & (1 << i) else "input_off", rotation)
                processor.run()
                self.assertEqual(grid[1, -1][0] == "lamp_on", word != 0)
                observed = sum((grid[pos][0] == "lamp_on") << i for i, pos in enumerate(lamps))
                self.assertEqual(observed, word, mode)

    def test_high_bit_survives_delay_and_memory_then_overflows(self):
        for mode in self.backends():
            grid = ChunkGrid()
            grid[-1, 1] = "input_on", 1
            # Fan each word into both inputs of an adder: 31 doublings produce bit 31.
            def double(x):
                grid[x, 1] = "path_+", 0
                grid[x, 0] = "path_L", 1
                grid[x + 1, 0] = "path_L", 2
                grid[x + 1, 1] = "add_u32", 1

            for x in range(0, 62, 2):
                double(x)
            grid[62, 1] = "delay_2", 1
            grid[63, 1] = "memory", 1
            grid[63, 2] = "input_on", 0
            grid[64, 1] = "path_+", 0
            grid[64, 2] = "lamp_off", 0
            double(65)
            grid[67, 1] = "lamp_on", 3
            processor = Processor(grid, self.tiles, mode)
            self.assertEqual(processor.backend, "Python" if mode == "python" else "Wasm")
            for tick in range(1, 6):
                processor.run()
                self.assertEqual(grid[64, 2][0] == "lamp_on", tick >= 4, (mode, tick))
                self.assertEqual(grid[67, 1][0], "lamp_off", (mode, tick))
