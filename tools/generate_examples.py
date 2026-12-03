"""Regenerate compact editable .lg examples using ordinary blocks and wires."""
from collections import defaultdict, deque
from pathlib import Path
import pickle
import random

from moduls.logic.chunk_grid import ChunkGrid
from moduls.logic.processing import Processor, OFFSETS
from moduls.logic.tileset import TileSet

ROOT=Path(__file__).resolve().parents[1]

class Circuit:
    def __init__(self, tiles):
        self.tiles=tiles
        self.field=ChunkGrid()
        self.wires=defaultdict(dict) # position -> net -> exact sides
        self.nets=defaultdict(list)
        self.ports={}

    def block(self, pos, key, rot=0, inputs=(), outputs=()):
        assert self.field[pos] is None, (pos,key)
        self.field[pos]=key,rot
        prop=self.tiles.get_properties(key)
        for names, sides in ((inputs,prop['input']),(outputs,prop['output'])):
            for name,side in zip(names,sides):
                if name is not None:
                    p=(side+rot)%4
                    self.nets[name].append((pos,p))
                    self.ports[pos,p]=name

    def comment(self,x,y,w,h,text):
        for yy in range(y,y+h):
            for xx in range(x,x+w):
                assert self.field[xx,yy] is None and (xx,yy) not in self.wires, (xx,yy,text)
                self.field[xx,yy]=('comment:'+text if (xx,yy)==(x,y) else 'comment',0)

    @staticmethod
    def move(pos,side):
        dx,dy=OFFSETS[side];return pos[0]+dx,pos[1]+dy

    def route(self, priority=()):
        keys=list(self.nets)
        rng=random.Random(42)
        original=dict((pos,tile) for (tile, positions) in self.field.tile_locations.items() for pos in positions)
        for attempt in range(100):
            self.wires.clear()
            if attempt:
                rng.shuffle(keys)
            try:
                self._route(priority if not attempt else keys)
                return
            except (ValueError, AssertionError) as exc:
                for pos in list(p for positions in self.field.tile_locations.values() for p in positions):
                    if pos not in original:self.field[pos]=None
                error=exc
        raise error

    def _route(self, priority=()):
        # All declared endpoints are reserved before routing, including unused ports.
        cells=[p for p,_ in self.ports]
        minx=min(x for x,y in cells)-5; maxx=max(x for x,y in cells)+5
        miny=min(y for x,y in cells)-5; maxy=max(y for x,y in cells)+5
        reserved=defaultdict(dict)
        for (pos,side),name in self.ports.items():
            other=self.move(pos,side)
            if self.field[other] is None:
                reserved[other][(side+2)%4]=name
            else:
                assert self.ports.get((other,(side+2)%4))==name, (pos,other,name)
        def allowed(pos,net,sides):
            if self.field[pos] is not None:return False
            if not(minx<=pos[0]<=maxx and miny<=pos[1]<=maxy):return False
            other=self.wires.get(pos,{})
            foreign=[p for n,p in other.items() if n!=net]
            sides=set(sides)|other.get(net,set())
            if foreign and (len(foreign)>1 or len(foreign[0])!=2 or len(sides)>2 or sides & foreign[0] or
                            any((s+2)%4 not in sides for s in sides) and len(sides)==2):return False
            for side in sides:
                if side in reserved.get(pos,{}) and reserved[pos][side]!=net:return False
                near=self.move(pos,side)
                if self.field[near] is not None and self.ports.get((near,(side+2)%4))!=net:return False
                if any((side+2)%4 in ps and n!=net for n,ps in self.wires.get(near,{}).items()):return False
            return True
        for net,endpoints in sorted(self.nets.items(), key=lambda item: (priority.index(item[0]) if item[0] in priority else len(priority),not item[0].startswith("op"),len(item[1]))):
            ends=[]
            for pos,side in endpoints:
                other=self.move(pos,side)
                if self.field[other] is not None:continue
                ends.append((other,(side+2)%4))
            if not ends:continue
            for p,s in ends:
                assert allowed(p,net,{s}), (net,p,s)
                self.wires[p].setdefault(net,set()).add(s)
            tree={ends[0][0]}
            for start,side in ends[1:]:
                if start in tree:continue
                queue=deque([(start,side)])
                prev={(start,side):None}; finish=None
                while queue:
                    p,inc=queue.popleft()
                    if p in tree and allowed(p,net,{inc}):finish=(p,inc);break
                    for out in range(4):
                        if out==inc or not allowed(p,net,{inc,out}):continue
                        nxt=self.move(p,out); state=(nxt,(out+2)%4)
                        if state not in prev and allowed(nxt,net,{state[1]}):
                            prev[state]=(p,inc);queue.append(state)
                if finish is None:raise ValueError(f'Cannot route {net} from {start}')
                node=finish
                while node is not None:
                    p,inc=node;self.wires[p].setdefault(net,set()).add(inc);tree.add(p)
                    old=prev[node]
                    if old is not None:
                        self.wires[old[0]].setdefault(net,set()).add((inc+2)%4)
                    node=old
        shapes={'path_I':{0,2},'path_L':{0,1},'path_T':{0,1,3},'path_+':{0,1,2,3}}
        for p,nets in self.wires.items():
            if len(nets)>1:
                assert sorted(map(len,nets.values()))==[2,2], (p,nets)
                self.field[p]='bridge_+',0;continue
            sides=next(iter(nets.values()))
            if len(sides)==1:sides=sides|{(next(iter(sides))+2)%4}
            for key,base in shapes.items():
                for r in range(4):
                    if {(s+r)%4 for s in base}==sides:
                        self.field[p]=key,r;break
                else:continue
                break
            else:raise ValueError((p,sides))

    def bank(self,x,y,name,value,digits=False):
        if digits:
            for n in range(11):self.block((x+n,y),f'digit_{n}_{"on" if n==value else "off"}',2,outputs=(name,))
        else:
            for i,n in enumerate((1,2,4,8)):
                self.block((x+i*2,y),f'weight_{n}_{"on" if value&n else "off"}',2,outputs=(name+str(i),))
            self.block((x+1,y+3),'add_u32',2,(name+'0',name+'1'),(name+'lo',))
            self.block((x+5,y+3),'add_u32',2,(name+'2',name+'3'),(name+'hi',))
            self.block((x+3,y+6),'add_u32',2,(name+'lo',name+'hi'),(name,))

    def save(self,name):
        Processor(self.field,self.tiles).run()
        with (ROOT/'examples'/name).open('wb') as f:pickle.dump({'version':'v0.2','field':self.field,'tileset':self.tiles},f)


def arithmetic(name,op):
    t=TileSet();t.load(str(ROOT/'moduls/logic'));t.path='moduls/logic'
    c=Circuit(t)
    c.bank(2,3,'a',13);c.bank(12,3,'b',6)
    c.block((10,13),op,2,('a','b'),('res',))
    c.block((8,17),'display_dec',0,('res',));c.block((12,17),'display_bin',0,('res',))
    if op=='absdiff':
        c.block((19,12),'lt_u32',2,('a','b'),('negative',));c.block((19,16),'lamp_off',0,('negative',))
    if op=='div_safe':
        c.block((19,12),'not',2,('b',),('error',));c.block((19,16),'lamp_off',0,('error',))
    c.comment(2,0,7,2,'A: 1  2  4  8');c.comment(12,0,7,2,'B: 1  2  4  8')
    c.comment(5,18,6,2,'Результат (DEC)');c.comment(12,18,6,2,'Результат (BIN)')
    if op in ('absdiff','div_safe'):c.comment(19,18,4,2,'Минус' if op=='absdiff' else 'B = 0')
    c.route();c.save(name)


def calculator():
    t=TileSet();t.load(str(ROOT/'moduls/logic'));t.path='moduls/logic'
    c=Circuit(t)
    c.bank(1,3,'a',8,True);c.bank(15,3,'b',3,True)
    for i in range(4):c.block((10+i,8),f'operation_{i+1}_{"on" if i==0 else "off"}',2,outputs=(f'op{i}',))
    for i,op in enumerate(('add_u32','sub_u32','mul_u32','div_safe')):
        x=3+i*7
        c.block((x,12),op,2,('a','b'),(f'r{i}',))
        c.block((x,16),'mask_word',2,(f'r{i}',f'op{i}'),('result',))
    c.block((8,20),'display_signed',0,('result',));c.block((16,20),'display_bin_signed',0,('result',))
    c.block((28,12),'not',2,('b',),('zero',));c.block((28,16),'and_2_u',2,('op3','zero'),('error',));c.block((28,20),'lamp_off',0,('error',))
    c.comment(1,0,11,2,'A — выберите число 0–10');c.comment(15,0,11,2,'B — выберите число 0–10')
    c.comment(8,5,8,2,'1: +   2: −   3: ×   4: ÷');c.comment(5,21,7,2,'Результат DEC');c.comment(14,21,7,2,'Результат BIN');c.comment(25,21,5,2,'Ошибка: B = 0')
    c.route();c.save('Калькулятор.lg')

def seven_segment():
    path=ROOT/'examples'/'Семисегментный дисплей.lg'
    with path.open('rb') as f:t=pickle.load(f)['tileset']
    c=Circuit(t)
    for i,n in enumerate((1,2,4,8)):
        c.block((1+2*i,3),f'weight_{n}_{"on" if n==2 or n==4 else "off"}',2,outputs=(f'b{i}',))
    c.block((2,6),'add_u32',2,('b0','b1'),('lo',))
    c.block((4,9),'add_u32',2,('lo','b2'),('low',))
    # The original editable segment functions take bits 0–2 as a word and bit 3 as a Boolean.
    for i,(fid,func) in enumerate(t.functions.items()):
        c.block((2+3*i,12),fid,0,('low','b3'),(f's{i}',))
    # Each lamp is a segment; their positions follow the outline of a digit.
    for i,(pos,rot) in enumerate([((11,16),0),((14,18),1),((14,22),1),((11,24),2),((8,22),3),((8,18),3),((11,20),0)]):
        c.block(pos,'lamp_off',rot,(f's{i}',))
    c.comment(1,0,7,2,'Вход: 1  2  4  8')
    c.comment(11,0,10,2,'Дешифратор 0–9; 10–15 погашены')
    c.route(("b3","low"));c.save(path.name)


def counter():
    t=TileSet();t.load(str(ROOT/'moduls/logic'));t.path='moduls/logic'
    c=Circuit(t)
    c.block((2,4),'clock_1',2,outputs=('clock',))
    c.block((8,6),'memory',0,('next','clock'),('count',))
    c.block((4,9),'digit_1_on',0,outputs=('one',))
    c.block((6,3),'add_u32',1,('count','one'),('inc',))
    c.block((12,3),'digit_7_on',2,outputs=('seven',))
    c.block((15,3),'digit_8_on',2,outputs=('eight',))
    c.block((13,6),'add_u32',2,('seven','eight'),('mask',))
    c.block((10,10),'and_u32',0,('inc','mask'),('next',))
    c.block((5,14),'display_dec',0,('count',));c.block((10,14),'display_bin',0,('count',))
    c.comment(2,0,10,2,'Четырёхбитный счётчик: 0–15')
    c.comment(3,15,5,2,'DEC');c.comment(9,15,6,2,'BIN')
    c.route();c.save('clock-counter-4bit.lg')


def matrix():
    t=TileSet();t.load(str(ROOT/'moduls/logic'));t.path='moduls/logic'
    c=Circuit(t)
    c.comment(0,0,9,2,'Матрица 8×8: верх — столбцы, слева — строки')
    for i in range(8):
        c.block((i+1,2),'input_on' if i in (1,2,5,6) else 'input_off',2)
        c.block((0,i+3),'input_on' if i in (1,5) else 'input_off',1)
        for x in range(8):
            c.block((x+1,i+3),'pixel_off')
    c.comment(0,11,9,2,'Ctrl + ПКМ: переключить вход. Пробел: такт. Enter: пуск.')
    c.save('Матричный экран.lg')


if __name__=='__main__':
    for name,op in [('Сумматор','add_u32'),('Вычитатель','absdiff'),('Умножитель','mul_u32'),('Делитель','div_safe')]:arithmetic(name+'.lg',op)
    calculator()
    seven_segment()
    counter()
    matrix()
