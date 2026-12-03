import pickle
import logging
from collections import defaultdict

from libs.UClass.UClass import UClass

logger = logging.getLogger("ChunkGrid")
logger.setLevel(logging.DEBUG)


def set_logger(_logger):
    global logger
    logger = _logger


class ChunkGrid(UClass):
    set_all_exceptions = {"default_item"}

    def __init__(self, chunk_size=32, store_tile_locations=False, default_item=lambda: None, title="ChunkGrid"):
        self.chunk_size = chunk_size
        self.chunks_field = {}
        self.store_tile_locations = store_tile_locations
        self.tile_locations = defaultdict(dict)
        self.default_item = default_item
        self.title = title

    def __getitem__(self, item):
        x, y = item
        size = self.chunk_size
        chunk = self.chunks_field.get((x // size, y // size))
        return self.default_item() if chunk is None else chunk[y % size][x % size]

    def __setitem__(self, key, value):
        x, y = pos = tuple(key)
        if self.store_tile_locations:
            old = self[pos]
            if old == value:
                return
            if old is not None:
                del self.tile_locations[old][pos]
            if value is not None:
                self.tile_locations[value][pos] = None
        size = self.chunk_size
        self.chunk((x // size, y // size))[y % size][x % size] = value

    def items_in(self, left, top, width, height):
        """Visit occupied cells in a half-open rectangle, skipping absent chunks."""
        if width <= 0 or height <= 0:
            return
        size = self.chunk_size
        right, bottom = left + width, top + height
        xs = range(left // size, (right - 1) // size + 1)
        ys = range(top // size, (bottom - 1) // size + 1)
        if len(xs) * len(ys) <= len(self.chunks_field):
            keys = ((x, y) for y in ys for x in xs)
        else:
            keys = ((x, y) for x, y in self.chunks_field if x in xs and y in ys)
        for cx, cy in keys:
            chunk = self.chunks_field.get((cx, cy))
            if chunk is None:
                continue
            ox, oy = cx * size, cy * size
            for y in range(max(top, oy), min(bottom, oy + size)):
                row = chunk[y - oy]
                for x in range(max(left, ox), min(right, ox + size)):
                    tile = row[x - ox]
                    if tile is not None:
                        yield (x, y), tile

    def chunk(self, chunk_pos, default=True):
        chunk = self.chunks_field.get(chunk_pos)
        if chunk:
            return chunk
        if default:
            chunk = self.pass_chunk()
            self.chunks_field[chunk_pos] = chunk
            return chunk
        logger.error(f"Error Grid.chunk({chunk_pos}, default={default})")
        return None

    def copy(self):
        obj = self.__class__(self.chunk_size, self.store_tile_locations)
        obj.chunks_field = dict(self.chunks_field)
        obj.tile_locations = defaultdict(dict, {tile: positions.copy()
                                                for tile, positions in self.tile_locations.items()})
        return obj

    def pass_chunk(self):
        return [[self.default_item() for _ in range(self.chunk_size)] for _ in range(self.chunk_size)]

    def xy2chunk_pos(self, xy):
        return xy[0] // self.chunk_size, xy[1] // self.chunk_size

    def clear(self):
        self.chunks_field = {}
        self.tile_locations = defaultdict(dict)

    def __setstate__(self, state):
        if "default_item" not in state:
            # Это костыль надо искать место где удаляеться или теряется default_item
            self.default_item = lambda: None
        self.__dict__.update(state)
        self.tile_locations = defaultdict(dict, {tile: dict.fromkeys(positions)
                                                for tile, positions in self.tile_locations.items()})

    def __getstate__(self):
        state = self.__dict__.copy()
        # Keep the existing .lg index format for readers using list-based locations.
        state["tile_locations"] = defaultdict(list, {tile: list(positions)
                                                     for tile, positions in self.tile_locations.items()})
        if "default_item" in state:
            del state['default_item']
        return state


def save(obj, f):
    pickle.dump(obj, file=f)


def load(f):
    return pickle.load(f)
