"""Regression coverage for the saved examples and annotations."""
from itertools import product
from pathlib import Path
import pickle
import unittest
from importlib.util import find_spec

from moduls.logic.annotations import rectangles
from moduls.logic.chunk_grid import ChunkGrid
from moduls.logic.editor_blocks import key_info, display_value
from moduls.logic.processing import Processor
from moduls.logic.tileset import TileSet

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    with (ROOT / 'examples' / name).open('rb') as stream:
        data = pickle.load(stream)
    return data['field'], data['tileset']


def keys(field, kind):
    return [(pos, info[1], rotation)
            for (key, rotation), positions in field.tile_locations.items()
            if (info := key_info(key)) and info[0] == kind for pos in positions]


def select(field, entries, kind, predicate):
    for pos, value, rotation in entries:
        field[pos] = f'{kind}_{value}_{"on" if predicate(pos, value) else "off"}', rotation


def displays(field):
    return [pos for (key, rotation), positions in field.tile_locations.items()
            if key.startswith('display_') for pos in positions]


class CompactExamples(unittest.TestCase):
    def modes(self):
        return ('python', 'auto') if find_spec('wasmtime') else ('python',)

    def test_arithmetic(self):
        for name, op in [('Сумматор', lambda a,b:a+b), ('Вычитатель', lambda a,b:abs(a-b)),
                         ('Умножитель', lambda a,b:a*b), ('Делитель', lambda a,b:a//b if b else 0)]:
            for mode in self.modes():
                field, tiles = load(name+'.lg')
                plan = Processor(field, tiles, mode)
                weights, outputs = keys(field,'weight'), displays(field)
                for a,b in product(range(16), repeat=2):
                    select(field,weights,'weight',lambda pos,v:(a if pos[0]<10 else b)&v)
                    plan.run()
                    for pos in outputs:
                        self.assertEqual(int(field[pos][0].split(':')[1]),op(a,b),(name,a,b,mode))
                    if name in ('Вычитатель','Делитель'):
                        self.assertEqual(field[19,16][0]=='lamp_on',a<b if name=='Вычитатель' else b==0)

    def test_calculator(self):
        for mode in self.modes():
            field, tiles = load('Калькулятор.lg')
            plan = Processor(field,tiles,mode)
            digits, ops, outputs = keys(field,'digit'), keys(field,'operation'), displays(field)
            for a,b,op in product(range(11),range(11),range(4)):
                select(field,digits,'digit',lambda pos,v:(a if pos[0]<14 else b)==v)
                select(field,ops,'operation',lambda pos,v:v==op+1)
                plan.run()
                expected=(a+b,(a-b)&0xffffffff,a*b,a//b if b else 0)[op]
                for pos in outputs:
                    self.assertEqual(int(field[pos][0].split(':')[1]),expected,(a,b,op,mode))
                self.assertEqual(field[28,20][0]=='lamp_on',op==3 and b==0)
            self.assertEqual(display_value('display_bin_signed:4294967295'),'-0001')
            self.assertEqual(display_value('display_bin:0'),'0000')

    def test_seven_segments(self):
        lamps=[(11,16),(14,18),(14,22),(11,24),(8,22),(8,18),(11,20)]
        patterns=['abcdef','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abc','abcdefg','abcdfg']
        for mode in self.modes():
            field,tiles=load('Семисегментный дисплей.lg')
            plan=Processor(field,tiles,mode)
            weights=keys(field,'weight')
            for value in range(16):
                select(field,weights,'weight',lambda pos,v:value&v)
                plan.run()
                observed=''.join(chr(97+i) for i,pos in enumerate(lamps) if field[pos][0]=='lamp_on')
                self.assertEqual(observed,patterns[value] if value<10 else '',(value,mode))

    def test_counter(self):
        for mode in self.modes():
            field,tiles=load('clock-counter-4bit.lg')
            plan=Processor(field,tiles,mode)
            for tick in range(35):
                plan.run()
                self.assertEqual(int(field[5,14][0].split(':')[1]),((tick+1)//2)%16)

    def test_comments_are_not_part_of_simulation(self):
        field=ChunkGrid(); tiles=TileSet(); tiles.load('moduls/logic')
        field[0,1]='input_on',0; field[0,0]='lamp_off',2
        plan=Processor(field,tiles)
        rev=field.revision
        for y in range(-3,-1):
            for x in range(-2,2): field[x,y]='comment',0
        field[-2,-3]='comment:long text',0
        self.assertEqual(rectangles(field),[(-2,-3,4,2)])
        self.assertEqual(field.revision,rev)
        plan.run(); self.assertEqual(field[0,0][0],'lamp_on')
        restored=pickle.loads(pickle.dumps(field))
        self.assertEqual(restored[-2,-3],('comment:long text',0))
        restored[-2,-3]=None
        self.assertEqual(set(rectangles(restored)),{(-1,-3,3,1),(-2,-2,4,1)})
        self.assertEqual(restored.revision,rev)

    def test_annotation_is_skipped_when_compiling(self):
        field=ChunkGrid(); tiles=TileSet(); tiles.load('moduls/logic')
        field[0,0]='comment:note',0
        plan=Processor(field,tiles)
        self.assertFalse(plan.operations)
        plan.run()
