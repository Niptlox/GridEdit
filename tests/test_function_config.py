import json
import unittest
from importlib.util import find_spec
from pathlib import Path

from moduls.logic.chunk_grid import ChunkGrid
from moduls.logic.processing import Processor, main
from moduls.logic.tileset import TileSet


class ConfiguredFunctions(unittest.TestCase):
    def setUp(self):
        self.tiles = TileSet()
        self.tiles.path = "moduls/logic"
        source = Path(self.tiles.path, "tileset.res").read_text()
        for old, new in (("lamp_on", "closed"), ("lamp_off", "open"),
                         ("input_on", "high"), ("input_off", "low")):
            source = source.replace(old, new)
        config = json.loads(source)
        props = dict(config["properties"])
        props["function"].update(input=[3], output=[1])
        self.tiles._load_data(config)

    def test_configured_state_change_preserves_plan(self):
        for mode in ("auto", "python"):
            field = ChunkGrid()
            field[0, 0] = "low", 0
            field[0, -1] = "open", 2
            main(field, self.tiles, self.fail, mode)
            plan = field._processor
            field[0, 0] = "high", 0
            main(field, self.tiles, self.fail, mode)
            self.assertIs(field._processor, plan)
            self.assertEqual(field[0, -1], ("closed", 2))

    def test_nested_word_calls_and_independent_delay_cells(self):
        body = ChunkGrid()
        body[0, 0] = "function_in_3", 3
        body[1, 0] = "delay_2", 1
        body[2, 0] = "function_out_1", 1
        inner = self.tiles.new_function("delay", body)
        wrapper = ChunkGrid()
        wrapper[0, 0] = "function_in_3", 3
        wrapper[1, 0] = inner["fid"], 0
        wrapper[2, 0] = "function_out_1", 1
        outer = self.tiles.new_function("nested", wrapper)
        for mode in ("python", "auto"):
            grid = ChunkGrid()
            for y, src, dst in ((0, 0, 1), (2, 3, 2)):
                grid[0, y] = f"function_in_{src}", 3
                grid[1, y] = outer["fid"], 0
                grid[2, y] = f"function_out_{dst}", 1
            plan = Processor(grid, self.tiles, mode)
            if mode == "auto" and find_spec("wasmtime"):
                self.assertEqual(plan.backend, "Wasm")
            plan.function_inputs = {0: 0xffffffff, 3: 0x80000001}
            for _ in range(3):
                plan.run()
            self.assertEqual(plan.function_results, {1: 0xffffffff, 2: 0x80000001})
            body[1, 0] = "diod", 1
            plan.function_inputs = {0: 17, 3: 32}
            plan.run()
            self.assertEqual(plan.function_results, {1: 17, 2: 32})
            body[1, 0] = "delay_2", 1
