"""Headless circuit tests: no Pygame imports or image mocks needed."""
from importlib.util import find_spec
from itertools import product
import unittest

from moduls.logic.chunk_grid import ChunkGrid
from moduls.logic.editor_blocks import display_value, pixel_properties
from moduls.logic.processing import Processor, OFFSETS


class LogicTiles:
    def __init__(self):
        self.properties = {}
        self.state_families = {}
        for base, hold in [('pixel', 0), ('pixel_glow', 16)]:
            prop = pixel_properties(base, hold)
            for key in prop['states']:
                self.properties[key] = prop
                self.state_families[key] = prop['states']
        states = tuple(f'source_{i}' for i in range(3))
        for i, key in enumerate(states):
            self.properties[key] = {'op': 'source', 'input': [], 'output': [0], 'value': i}
            self.state_families[key] = states
        self.properties['display_dec'] = {'op': 'word_indicator', 'input': [0], 'output': []}

    def get_properties(self, key):
        return self.properties[key.partition(':')[0]]


class Pixels(unittest.TestCase):
    def modes(self):
        return ('python', 'auto') if find_spec('wasmtime') else ('python',)

    def processor(self, field, mode):
        plan = Processor(field, LogicTiles(), mode)
        if mode == 'auto':
            self.assertEqual(plan.backend, 'Wasm')
        return plan

    def test_display_value_all_types(self):
        for value in (0, 1, 15, 2**31, 2**32-1):
            signed = value if value < 2**31 else value-2**32
            for key, expected in [('display_dec', str(value)), ('display_signed', str(signed)),
                                  ('display_bin', format(value, '04b')),
                                  ('display_bin_signed', ('-' if signed < 0 else '') + format(abs(signed), '04b'))]:
                self.assertEqual(display_value(f'{key}:{value}'), expected)

    def test_matrix_signals_and_revisions(self):
        for mode in self.modes():
            field = ChunkGrid()
            n = 8
            for x in range(n):
                field[x,-1] = 'source_0', 2
                field[x,n] = 'display_dec', 0
            for y in range(n):
                field[-1,y] = 'source_0', 1
                field[n,y] = 'display_dec', 3
                for x in range(n):
                    field[x,y] = 'pixel_off', 0
            plan = self.processor(field, mode)
            rev = field.revision
            for phase in range(12):
                cols = [(x+phase) % 3 for x in range(n)]
                rows = [(2*y+phase) % 3 for y in range(n)]
                for x, v in enumerate(cols): field[x,-1] = f'source_{v}', 2
                for y, v in enumerate(rows): field[-1,y] = f'source_{v}', 1
                plan.run()
                for x,y in product(range(n), repeat=2):
                    self.assertEqual(field[x,y][0] == 'pixel_on', cols[x] == rows[y] == 1)
                for x, v in enumerate(cols): self.assertEqual(field[x,n][0], f'display_dec:{v}')
                for y, v in enumerate(rows): self.assertEqual(field[n,y][0], f'display_dec:{v}')
                self.assertEqual(field.revision, rev)

    def test_rotation_and_disconnected_input(self):
        for mode, rot in product(self.modes(), range(4)):
            field = ChunkGrid()
            field[0,0] = 'pixel_off', rot
            for side in (0,3):
                p = (side+rot)%4
                field[OFFSETS[p]] = 'source_1', (p+2)%4
            for side in (2,1):
                p = (side+rot)%4
                field[OFFSETS[p]] = 'display_dec', (p+2)%4
            plan = self.processor(field, mode)
            plan.run()
            self.assertEqual(field[0,0], ('pixel_on', rot))
            for side in (2,1): self.assertEqual(field[OFFSETS[(side+rot)%4]][0], 'display_dec:1')
            field[OFFSETS[rot]] = None
            plan = self.processor(field, mode)
            plan.run()
            self.assertEqual(field[0,0], ('pixel_off', rot))
            self.assertEqual(field[OFFSETS[(2+rot)%4]][0], 'display_dec:0')
            self.assertEqual(field[OFFSETS[(1+rot)%4]][0], 'display_dec:1')

    def test_persistence_is_visual_only(self):
        for mode in self.modes():
            field = ChunkGrid()
            field[0,-1] = 'source_1', 2
            field[-1,0] = 'source_1', 1
            field[0,0] = 'pixel_glow_off', 0
            field[1,0] = 'display_dec', 3
            plan = self.processor(field, mode)
            plan.run()
            field[-1,0] = 'source_0', 1
            for _ in range(16):
                plan.run()
                self.assertEqual(field[0,0][0], 'pixel_glow_on')
                self.assertEqual(field[1,0][0], 'display_dec:0')
            plan.run()
            self.assertEqual(field[0,0][0], 'pixel_glow_off')

    def test_scanning_x_pattern(self):
        for mode in self.modes():
            field = ChunkGrid()
            for i in range(8):
                field[i,-1] = 'source_0', 2
                field[-1,i] = 'source_0', 1
                for j in range(8): field[j,i] = 'pixel_glow_off', 0
            plan = self.processor(field, mode)
            for y in range(8):
                for x in range(8):
                    field[x,-1] = f'source_{int(x in (y,7-y))}', 2
                    field[-1,x] = f'source_{int(x == y)}', 1
                plan.run()
            for x,y in product(range(8), repeat=2):
                self.assertEqual(field[x,y][0] == 'pixel_glow_on', x in (y,7-y))


if __name__ == '__main__':
    unittest.main()
