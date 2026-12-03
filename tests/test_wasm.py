from importlib.util import find_spec
from pathlib import Path
import pickle
import unittest

from moduls.logic.chunk_grid import ChunkGrid
from moduls.logic.processing import Processor, main
from moduls.logic.tileset import TileSet


@unittest.skipUnless(find_spec("wasmtime"), "install wasmtime for native backend tests")
class WasmTests(unittest.TestCase):
    def test_example_matches_python_each_tick(self):
        source = Path("tests/fixtures/clock-counter-2bit.lg").read_bytes()
        circuits = [pickle.loads(source) for _ in range(2)]
        processors = [Processor(c["field"], c["tileset"], mode)
                      for c, mode in zip(circuits, ("auto", "python"))]
        self.assertEqual([p.backend for p in processors], ["Wasm", "Python"])
        for tick in range(1, 65):
            for processor in processors:
                processor.run()
            for pos in ((9, 6), (9, 2)):
                self.assertEqual(processors[0].field[pos], processors[1].field[pos], (tick, pos))

    def test_edits_and_function_terminals(self):
        field, tiles = ChunkGrid(), TileSet()
        tiles.load("moduls/logic")
        field[0, 0] = "input_off", 0
        field[0, -1] = "delay_2", 0
        field[0, -2] = "lamp_off", 2
        main(field, tiles, self.fail)
        compiled = field._processor
        self.assertEqual(compiled.backend, "Wasm")
        field[0, 0] = "input_on", 0
        for value in ("lamp_off", "lamp_off", "lamp_on"):
            main(field, tiles, self.fail)
            self.assertEqual(field[0, -2][0], value)
            self.assertIs(field._processor, compiled)
        field[0, 1] = "function_in_0", 0
        main(field, tiles, self.fail)
        self.assertEqual(field._processor.backend, "Wasm")
        field[0, 1] = None
        main(field, tiles, self.fail)
        self.assertEqual(field._processor.backend, "Wasm")
        self.assertIsNot(field._processor, compiled)
