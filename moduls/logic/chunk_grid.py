from .processing import main
from .annotations import is_comment
from .editor_blocks import display_base
from libs.ChunkGrid import ChunkGrid as _ChunkGrid


class ChunkGrid(_ChunkGrid):
    def __init__(self, ):
        super(ChunkGrid, self).__init__(chunk_size=32, store_tile_locations=True, default_item=lambda: None,
                                        title="ChunkGrid")
        self.function_input = {}
        self.function_result = {}

    revision = 0
    comment_revision = 0

    def __setitem__(self, pos, value):
        old = self[pos]
        if value == old:
            return
        super().__setitem__(pos, value)
        if old and not self.tile_locations[old]:
            del self.tile_locations[old]
        if getattr(self, "_view_changes", None) is not None:
            self._view_changes.add(pos)
        old_comment = old is not None and is_comment(old[0])
        new_comment = value is not None and is_comment(value[0])
        if old_comment or new_comment:
            self.comment_revision += 1
            if (old is None or old_comment) and (value is None or new_comment):
                return
        if old and value and old[1] == value[1]:
            if display_base(old[0]) and display_base(old[0]) == display_base(value[0]):
                return
            states = getattr(self, "_state_families", {}).get(old[0], ())
            if value[0] in states:
                return
        self.revision += 1

    def clear(self):
        super().clear()
        self.revision += 1
        self.comment_revision += 1

    def set_all(self, obj):
        revision = self.revision
        comment_revision = self.comment_revision
        super().set_all(obj)
        self.revision = revision + 1
        self.comment_revision = comment_revision + 1
        self._processor = None

    def __getstate__(self):
        state = super().__getstate__()
        state.pop("_view_changes", None)
        state.pop("_processor", None)
        state.pop("_state_families", None)
        return state

    def set_tile_key(self, pos, tile_key):
        self[pos] = tile_key, self[pos][1]

    def get_poss_of_tile(self, tile_key):
        res = []
        for rot in 0, 1, 2, 3:
            tile = tile_key, rot
            for pos in self.tile_locations.get(tile, []):
                res.append(pos)
        return res

    def run_function(self, function_d, input_val, tileset):
        field = function_d["field"]
        field.function_input = dict(zip(function_d["input"], input_val))
        field.function_result.clear()
        if not main(field, tileset):
            raise ValueError("Function evaluation failed")
        return [field.function_result.get(port, 0) for port in function_d["output"]]

    def get_function_input(self, num):
        return self.function_input.get(num)

    def set_function_input(self, num, value):
        self.function_input[num] = value

    def set_function_result(self, num, value):
        self.function_result[num] = value

    def get_function_result(self, num, default=False):
        return self.function_result.get(num, default)
