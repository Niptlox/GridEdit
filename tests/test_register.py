"""Headless register and actual pixel-raster regression tests."""
from importlib.util import find_spec
import unittest

from moduls.logic.chunk_grid import ChunkGrid
from moduls.logic.editor_blocks import register_properties, display_base, display_value
from moduls.logic.indicator_art import indicator_rgba, pixel_rgba, text_layout
from moduls.logic.processing import Processor, OFFSETS
from moduls.logic.wasm import Layout, emit


class RegisterTiles:
    state_families = {}
    properties = {
        'register_u32': register_properties(),
        'data': {'input': [], 'output': [0], 'op': 'argument', 'port': 0},
        'write': {'input': [], 'output': [0], 'op': 'argument', 'port': 1},
        'read': {'input': [0], 'output': [], 'op': 'result', 'port': 2},
        'add': {'input': [2, 3], 'output': [0], 'op': 'add'},
    }

    def get_properties(self, key):
        return self.properties[display_base(key) or key]


class RegisterTests(unittest.TestCase):
    def circuit(self, rot, mode):
        field = ChunkGrid()
        field[0,0] = 'register_u32', rot
        for port, key in ((2,'data'),(1,'write'),(0,'read')):
            side = (port+rot)%4
            field[OFFSETS[side]] = key, (side+2)%4
        plan = Processor(field, RegisterTiles(), mode)
        self.assertEqual(plan.backend, 'Wasm' if mode == 'auto' else 'Python')
        return field, plan

    def modes(self):
        return ('python', 'auto') if find_spec('wasmtime') else ('python',)

    def test_write_hold_zero_and_all_rotations(self):
        for mode in self.modes():
            for rot in range(4):
                field, plan = self.circuit(rot, mode)
                revision = field.revision
                for data, write, expected in [
                    (13,0,0), (13,1,0), (7,0,13), (0xffffffff,1,13),
                    (0x80000000,2,0xffffffff), (99,0,0x80000000),
                    (0,1,0x80000000), (123,0,0), (0x12345678,1,0),
                    (5,0,0x12345678),
                ]:
                    plan.function_inputs = {0:data,1:write}
                    plan.run()
                    self.assertEqual(plan.function_results[2], expected)
                    self.assertEqual(field[0,0], (f'register_u32:{expected}',rot))
                    self.assertEqual(field.revision, revision)

    def test_recompile_starts_at_zero(self):
        for mode in self.modes():
            field, plan = self.circuit(0,mode)
            plan.function_inputs = {0:9,1:1}
            plan.run(); plan.run()
            self.assertEqual(field[0,0][0], 'register_u32:9')
            plan = Processor(field, RegisterTiles(), mode)
            plan.run()
            self.assertEqual(field[0,0][0], 'register_u32:0')
            self.assertEqual(plan.function_results[2], 0)

    def test_wasm_emission_register_observer(self):
        _, plan = self.circuit(0,'python')
        layout = Layout()
        emit(plan,layout,'$root',None,None)
        self.assertEqual(len(layout.sources), 2)
        self.assertEqual(len(layout.indicators), 2)
        self.assertIs(layout.indicators[0][1], plan.register_indicators[0,0])
        self.assertIn('i32.load local.set', layout.functions[0])
        self.assertIn('select i32.store', layout.functions[0])
        self.assertEqual(layout.size, 20)


class ArtTests(unittest.TestCase):
    def test_every_mode_and_zoom_raster(self):
        for base in ('display_dec','display_bin','display_signed','display_bin_signed','register_u32'):
            for v in (0,1,15,2**31,2**32-1):
                label = display_value(f'{base}:{v}')
                for rot in range(4):
                    for side in (1,8,16,32,64):
                        art = indicator_rgba(base,label,rot,side)
                        self.assertEqual(len(art),side*side*4)
                self.assertNotEqual(indicator_rgba(base,label,0,16),indicator_rgba(base,label,1,16))
                lines, _ = text_layout(label,48,36)
                self.assertEqual(''.join(lines),label)

    def test_four_bit_readout_and_truncation_marker(self):
        self.assertEqual(text_layout('1010',12,9,True),(['1010'],1))
        self.assertTrue(text_layout('4294967295',12,9)[0][0].startswith('…'))

    def test_four_pixel_textures_are_distinct(self):
        self.assertEqual(len({pixel_rgba(a,g) for a in (False,True) for g in (False,True)}),4)
        for a in (False,True):
            for g in (False,True):
                self.assertEqual(len(pixel_rgba(a,g)),16*16*4)


if __name__ == '__main__':
    unittest.main()
