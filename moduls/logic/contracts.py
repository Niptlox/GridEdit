"""Black-box block checks using real fields and the editor's processing entry point."""
from functools import lru_cache
from itertools import product
from importlib.util import find_spec
import json
from pathlib import Path

from .chunk_grid import ChunkGrid
from .processing import main
from .tileset import TileSet
from .test_ticks import TickTests  # Also run the multi-tick regression suite.

ROOT = Path(__file__).parent
SIDES = ((0, -1), (1, 0), (0, 1), (-1, 0))


def block_ids():
    return [key for key, _ in json.loads((ROOT / "tileset.res").read_text())["properties"]]


@lru_cache(maxsize=1)
def tiles():
    result = TileSet()
    result.load(str(ROOT))
    return result


def expect(actual, expected, context):
    if actual != expected:
        raise AssertionError(f"{context}: expected {expected!r}, got {actual!r}")


def step(grid, tileset=None):
    def fail(message):
        raise AssertionError(message)
    main(grid, tileset or tiles(), fail)


def source(grid, side, value):
    grid[SIDES[side]] = ("input_on" if value else "input_off", (side + 2) % 4)


def probe(grid, side):
    grid[SIDES[side]] = ("lamp_off", (side + 2) % 4)


def lit(grid, side):
    return grid[SIDES[side]][0] == "lamp_on"


# Port numbers here describe the expected unrotated layout, independently of tileset.res.
GATES = {
    "diod": ((2,), 0, any), "not": ((2,), 0, lambda bits: not bits[0]),
    "and_2_u": ((1, 2), 0, all), "and_2_r": ((0, 2), 1, all),
    "and_3_u": ((1, 2, 3), 0, all), "or_2_u": ((1, 2), 0, any),
    "or_2_r": ((0, 2), 1, any), "or_3_u": ((1, 2, 3), 0, any),
    "xor": ((1, 2), 0, lambda bits: bits[0] != bits[1]),
}


def gate(key):
    inputs, output, expected = GATES[key]
    for rotation in range(4):
        grid = ChunkGrid()
        grid[0, 0] = key, rotation
        out = (output + rotation) % 4
        probe(grid, out)
        for bits in product((False, True), repeat=len(inputs)):
            for side, value in zip(inputs, bits):
                source(grid, (side + rotation) % 4, value)
            step(grid)
            expect(lit(grid, out), expected(bits), (key, rotation, bits))


CHANNELS = {"path_I": [(0, 2)], "path_L": [(0, 1)], "path_+": [(0, 1, 2, 3)],
            "bridge_+": [(0, 2), (1, 3)]}


def wire(key):
    for rotation, drive in product(range(4), repeat=2):
        grid = ChunkGrid()
        grid[0, 0] = key, rotation
        source(grid, drive, True)
        others = set(range(4)) - {drive}
        for side in others:
            probe(grid, side)
        step(grid)
        for side in others:
            connected = any((drive - rotation) % 4 in channel and (side - rotation) % 4 in channel
                            for channel in CHANNELS[key])
            expect(lit(grid, side), connected, (key, rotation, drive, side))


def io_block(key):
    grid = ChunkGrid()
    if key.startswith("input_"):
        grid[0, 0] = key, 0
        probe(grid, 0)
        step(grid)
        expect(lit(grid, 0), key == "input_on", key)
    else:
        for value in (True, False):
            grid[0, 0] = key, 0
            source(grid, 0, value)
            step(grid)
            expect(grid[0, 0][0], "lamp_on" if value else "lamp_off", (key, value))


def bus(key):
    grid = ChunkGrid()
    grid[0, 0] = key, 0
    if key == "packer3to1":
        # Observe the raw bus through a function output terminal.
        grid[1, 0] = "function_out_1", 1
    else:
        grid[-1, 0] = "function_in_0", 3
        for side in (0, 1, 2):
            probe(grid, side)
    for bits in product((False, True), repeat=3):
        word = bits[0] + 2 * bits[1] + 4 * bits[2]
        if key == "packer3to1":
            for side, value in zip((0, 3, 2), bits):
                source(grid, side, value)
            step(grid)
            expect(grid.function_result[1], word, (key, bits))
        else:
            grid.function_input[0] = word
            step(grid)
            expect(tuple(lit(grid, side) for side in (0, 1, 2)), bits, (key, bits))


def terminal(key):
    grid = ChunkGrid()
    grid[0, 0] = key, 0
    port = int(key[-1])
    for value in (True, False):
        if key.startswith("function_in_"):
            grid.function_input = {0: not value, 3: not value, port: value}
            probe(grid, 2)
            step(grid)
            expect(lit(grid, 2), value, (key, value))
        else:
            source(grid, 2, value)
            step(grid)
            expect(grid.function_result, {port: value}, (key, value))


def function_block(key):
    # 'function' is a template. Instantiate it through the editor's factory.
    local_tiles = TileSet()
    local_tiles.load(str(ROOT))
    body = ChunkGrid()
    for x, src, dest in [(0, 0, 1), (2, 3, 2)]:
        body[x, 0] = f"function_in_{src}", 0
        body[x, 1] = f"function_out_{dest}", 2
    instance = local_tiles.new_function("test", body)
    grid = ChunkGrid()
    grid[0, 0] = instance["fid"], 0
    probe(grid, 1)
    probe(grid, 2)
    for bits in product((False, True), repeat=2):
        source(grid, 0, bits[0])
        source(grid, 3, bits[1])
        step(grid, local_tiles)
        expect((lit(grid, 1), lit(grid, 2)), bits, (key, bits))


def sequential(key):
    grid = ChunkGrid()
    grid[0, 0] = key, 0
    probe(grid, 0)
    expected = {"clock_1": [1, 0, 1, 0, 1], "delay_2": [0, 0, 1, 0, 0],
                "memory": [0, 1, 1, 1, 0]}[key]
    for tick, value in enumerate(expected):
        if key != "clock_1":
            source(grid, 2, tick == 0)
        if key == "memory":
            source(grid, 1, tick in (0, 3))
        step(grid)
        expect(lit(grid, 0), value, (key, f"tick {tick + 1}"))


def set_reset(key):
    grid = ChunkGrid()
    grid[0, 0] = key, 0
    probe(grid, 1)
    # A stored value is visible on the following tick.
    for write, reset, expected in [(1, 0, 0), (0, 0, 1), (0, 1, 1), (0, 0, 0),
                                   (1, 0, 0), (1, 1, 1), (0, 0, 0)]:
        source(grid, 0, write)
        source(grid, 2, reset)
        step(grid)
        expect(lit(grid, 1), expected, (key, write, reset))


def add_word(key):
    grid = ChunkGrid()
    grid[0, 0] = key, 0
    grid[0, 1] = "function_in_0", 2
    grid[-1, 0] = "function_in_3", 3
    grid[0, -1] = "function_out_1", 0
    for a, b, expected in [(5, 9, 14), (0xffffffff, 1, 0), (0x80000000, 0x80000000, 0)]:
        grid.function_input = {0: a, 3: b}
        step(grid)
        expect(grid.function_result[1], expected, (key, a, b))


# (bottom word, left word, right control, expected output words)
WORD_CASES = {
    "sub_u32": [(0, 1, 0, (0xffffffff,)), (9, 4, 0, (5,))],
    "mul_u32": [(7, 6, 0, (42,)), (0x80000001, 2, 0, (2,))],
    "eq_u32": [(7, 6, 0, (0,)), (0xffffffff, 0xffffffff, 0, (1,))],
    "lt_u32": [(0xffffffff, 0, 0, (0,)), (1, 0x80000000, 0, (1,)), (7, 7, 0, (0,))],
    "and_u32": [(0xac, 0xca, 0, (0x88,))],
    "or_u32": [(0xac, 0xca, 0, (0xee,))],
    "xor_u32": [(0xac, 0xca, 0, (0x66,))],
    "not_u32": [(0x80000001, 0, 0, (0x7ffffffe,))],
    "popcount_u32": [(0, 0, 0, (0,)), (0xffffffff, 0, 0, (32,)), (0x80000007, 0, 0, (4,))],
    "shl_u32": [(0x80000003, 33, 0, (6,)), (1, 31, 0, (0x80000000,))],
    "shr_u32": [(0x80000003, 33, 0, (0x40000001,))],
    "rotl_u32": [(0x80000003, 33, 0, (7,)), (0x80000003, 32, 0, (0x80000003,))],
    "mux_u32": [(12, 0xffffffff, 0, (12,)), (12, 0xffffffff, 1, (0xffffffff,))],
    "demux_u32": [(0xffffffff, 0, 0, (0xffffffff, 0)), (5, 0, 1, (0, 5))],
    "delay_1": [(0xffffffff, 0, 0, (0,)), (7, 0, 0, (0xffffffff,)), (0, 0, 0, (7,))],
}


def word_block(key):
    prop = tiles().get_properties(key)
    # Rotate the entire fixture so pin routing is exercised in all orientations.
    for backend in ("python", "auto"):
        for rotation in range(4):
            grid = ChunkGrid()
            grid[0, 0] = key, rotation

            def attach(side, tile, base_rotation):
                grid[SIDES[(side + rotation) % 4]] = tile, (base_rotation + rotation) % 4

            attach(2, "function_in_0", 2)
            if 3 in prop["input"]:
                attach(3, "function_in_3", 3)
            attach(0, "function_out_1", 0)
            if 3 in prop["output"]:
                attach(3, "function_out_2", 3)
            for a, b, selector, expected in WORD_CASES[key]:
                if 1 in prop["input"]:
                    attach(1, "input_on" if selector else "input_off", 3)
                grid.function_input = {0: a, 3: b}
                errors = []
                expect(main(grid, tiles(), errors.append, backend), True, (key, errors))
                if backend == "auto" and find_spec("wasmtime"):
                    expect(grid._processor.backend, "Wasm", key)
                observed = tuple(grid.function_result[i] for i in range(1, 1 + len(expected)))
                expect(observed, expected, (key, backend, rotation, a, b, selector))


CHECKS = {
    **dict.fromkeys(WORD_CASES, word_block),
    "add_u32": add_word,
    "memory_sr": set_reset,
    **dict.fromkeys(GATES, gate),
    **dict.fromkeys(CHANNELS, wire),
    **dict.fromkeys(("input_off", "input_on", "lamp_on", "lamp_off"), io_block),
    **dict.fromkeys(("packer3to1", "unpacker1to3"), bus),
    **dict.fromkeys(("function_in_0", "function_in_3", "function_out_1", "function_out_2"), terminal),
    **dict.fromkeys(("clock_1", "delay_2", "memory"), sequential),
    "function": function_block,
}
