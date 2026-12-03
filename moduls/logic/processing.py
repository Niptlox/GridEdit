"""Compile grid connections once, then advance all sequential blocks together."""
from collections import deque
from graphlib import CycleError, TopologicalSorter

from .word_ops import I32

OFFSETS = ((0, -1), (1, 0), (0, 1), (-1, 0))


def neighbor(pos, side):
    dx, dy = OFFSETS[side]
    return (pos[0] + dx, pos[1] + dy), (side + 2) % 4


def uint32(value):
    if isinstance(value, (list, tuple)):
        # Older saved function inputs used lists in connector order, low bit first.
        return sum(int(bool(bit)) << i for i, bit in enumerate(value[:32]))
    return value & 0xffffffff


def pack(bits):
    return sum(int(bool(bit)) << i for i, bit in enumerate(bits))


def unpack(word, width):
    return [(word >> i) & 1 for i in range(width)]


def signal(values, drivers):
    # Wires carry the first active driver, including a packed bus value.
    for driver in drivers:
        value = values[driver]
        if value:
            return value
    return 0


class Processor:
    def __init__(self, field, tileset, backend="python", ancestors=()):
        self.field = field
        self.tileset = tileset
        self.revision = field.revision
        if id(field) in ancestors:
            raise ValueError("Recursive circuit function")
        self.ancestors = (*ancestors, id(field))
        self.requested_backend = backend
        field._state_families = getattr(tileset, "state_families", {})
        self.tick = 0
        self.state = {}
        self.reset_cells = set()
        self.children = {}
        self.body_revisions = {}
        self.inputs = {}
        self.outputs = {}
        self.operations = {}
        self.clock = {}
        self.function_inputs = {}
        self.function_results = {}
        self.pixel_indicators = {}
        self.register_indicators = {}
        self.compile()
        self.native_step = None
        if backend == "auto":
            from .wasm import build
            self.native_step = build(self)
        elif backend != "python":
            raise ValueError(f"Unknown simulation backend: {backend}")
        self.backend = "Wasm" if self.native_step is not None else "Python"

    def compile(self):
        gates = {}
        wires = {}
        sources = set()
        for (key, rotation), positions in self.field.tile_locations.items():
            prop = self.tileset.get_properties(key)
            if prop.get("annotation"):
                continue
            for pos in positions:
                outputs = tuple((pos, (side + rotation) % 4) for side in prop["output"])
                if prop.get("path"):
                    for port in outputs:
                        local = (port[1] - rotation) % 4
                        sides = prop.get("paths", {}).get(str(local), prop["output"])
                        wires[port] = [(pos, (s + rotation) % 4) for s in sides]
                else:
                    gates[pos] = (key, rotation, prop)
                    self.outputs[pos] = outputs
                    sources.update(outputs)

        # Flood each connected wire channel once. Bridge channels stay independent.
        nets = {}
        for start in wires:
            if start in nets:
                continue
            channel = {start}
            pending = [start]
            drivers = set()
            while pending:
                port = pending.pop()
                other = neighbor(*port)
                if other in sources:
                    drivers.add(other)
                for candidate in (*wires[port], other):
                    if candidate in wires and candidate not in channel:
                        channel.add(candidate)
                        pending.append(candidate)
            shared = tuple(sorted(drivers))
            for port in channel:
                nets[port] = shared

        order = TopologicalSorter()
        for pos, (key, rotation, prop) in gates.items():
            inputs = []
            for side in prop["input"]:
                other = neighbor(pos, (side + rotation) % 4)
                inputs.append((other,) if other in sources else nets.get(other, ()))
            self.inputs[pos] = inputs
            if "delay" in prop:
                ticks = prop["delay"]
                if type(ticks) is not int or ticks < 1:
                    raise ValueError("delay must be a positive tick count")
                self.state[pos] = deque([0] * ticks, maxlen=ticks)
            elif prop.get("memory"):
                if prop["memory"] == "set_reset":
                    self.reset_cells.add(pos)
                self.state[pos] = deque([0], maxlen=1)
                if prop.get("show_word"):
                    self.register_indicators[pos] = self.word_indicator(pos, key, rotation)
            elif "clock" in prop:
                period = prop["clock"]
                if type(period) is not int or period < 1:
                    raise ValueError("clock must be a positive half-period")
                self.clock[pos] = period
            else:
                self.operations[pos] = self.operation(pos, key, rotation, prop)
                order.add(pos, *(p for net in inputs for p, side in net))
        try:
            self.order = [p for p in order.static_order() if p in self.operations]
        except CycleError as exc:
            raise ValueError("Combinational loop: insert a delay or memory cell") from exc

    def word_indicator(self, pos, key, rotation):
        base = key.partition(':')[0]
        def indicate(args):
            self.field[pos] = f'{base}:{args[0]}', rotation
        return indicate

    def operation(self, pos, key, rotation, prop):
        op = prop.get("op", prop.get("wasm_op"))
        if op and op.startswith("i32."):
            operation = I32[op[4:]]
            return lambda args: operation(*args)
        if op == "source":
            return lambda args: self.tileset.get_properties(self.field[pos][0])["value"]
        if op == "indicator":
            def indicate(args):
                key = prop["states"][bool(args[0])]
                if self.field[pos][0] != key:
                    self.field[pos] = key, rotation
            return indicate
        if op == "pixel":
            # The two signals continue independently; only the visual state uses AND.
            remaining = 0
            hold = prop["hold"]
            def indicate_pixel(args):
                nonlocal remaining
                if args[0] == 1:
                    remaining = hold + 1
                else:
                    remaining = max(0, remaining - 1)
                key = prop["states"][remaining > 0]
                if self.field[pos][0] != key:
                    self.field[pos] = key, rotation
            self.pixel_indicators[pos] = indicate_pixel
            def pixel(args):
                indicate_pixel([int(args[0] == 1 and args[1] == 1)])
                return args
            return pixel
        if op == "word_indicator":
            return self.word_indicator(pos, key, rotation)
        if op == "argument":
            return lambda args: uint32(self.function_inputs.get(prop["port"], 0))
        if op == "result":
            return lambda args: self.function_results.__setitem__(prop["port"], args[0])
        if prop.get("is_function"):
            def call(inputs):
                child = self.children.get(pos)
                field = prop["field"]
                if child is None or child.revision != field.revision:
                    child = Processor(field, self.tileset, self.requested_backend, self.ancestors)
                    self.children[pos] = child
                child.function_inputs = dict(zip(prop["input"], inputs))
                child.run()
                results = [child.function_results.get(port, 0) for port in prop["output"]]
                return results[0] if len(results) == 1 else results
            return call

        operations = {
            "div_safe": lambda args: args[0] // args[1] if args[1] else 0,
            "absdiff": lambda args: abs(args[0]-args[1]),
            "mask_word": lambda args: args[0] if args[1] else 0,
            "bit_not": lambda args: ~args[0],
            "mux": lambda args: args[1] if args[2] else args[0],
            "demux": lambda args: (0, args[0]) if args[1] else (args[0], 0),
            "copy": lambda args: args[0],
            "not": lambda args: not args[0],
            "add": sum, "and": all, "or": any,
            "xor": lambda args: sum(map(bool, args)) % 2,
            "pack": pack,
            "unpack": lambda args: unpack(args[0], len(prop["output"])),
        }
        if op in operations:
            return operations[op]
        def switch(key):
            if self.field[pos][0] != key:
                self.field[pos] = key, rotation

        custom = eval(prop["processing"], {
            "any_v": any,
            "pack": pack,
            "unpack": unpack,
            "all_v": all,
            "switch": switch,
            "get_input": lambda port: uint32(self.function_inputs.get(port, 0)),
            "set_result": lambda port, value: self.function_results.__setitem__(port, value),
        })

        return lambda args: custom(args[0] if len(args) == 1 else args)

    def _rebuild_native(self):
        from .wasm import build
        self.body_revisions.clear()
        self.native_step = build(self)
        self.backend = "Wasm" if self.native_step else "Python"
        self.tick = 0

    def run(self):
        if any(field.revision != revision for field, revision in self.body_revisions.items()):
            self._rebuild_native()
        if self.native_step is not None:
            self.native_step(self.tick)
            self.tick += 1
            return
        values = {}
        for pos, history in self.state.items():
            values[self.outputs[pos][0]] = history[0]
            if pos in self.register_indicators:
                self.register_indicators[pos]([history[0]])
        for pos, period in self.clock.items():
            values[self.outputs[pos][0]] = (self.tick // period) % 2 == 0
        for pos in self.order:
            args = [signal(values, net) for net in self.inputs[pos]]
            result = self.operations[pos](args)
            ports = self.outputs[pos]
            if len(ports) == 1:
                values[ports[0]] = uint32(result)
            elif ports:
                parts = result if isinstance(result, (list, tuple)) else ()
                for i, port in enumerate(ports):
                    values[port] = uint32(parts[i]) if i < len(parts) else 0
        for pos, history in self.state.items():
            inputs = self.inputs[pos]
            if pos in self.reset_cells:
                if signal(values, inputs[1]):
                    history.append(False)
                elif signal(values, inputs[0]):
                    history.append(True)
            elif len(inputs) == 1 or signal(values, inputs[1]):
                history.append(signal(values, inputs[0]))
        self.tick += 1


def main(tile_grid, tileset, log=print, backend="auto"):
    try:
        processor = getattr(tile_grid, "_processor", None)
        if (processor is None or processor.revision != tile_grid.revision
                or processor.tileset is not tileset or processor.requested_backend != backend):
            processor = tile_grid._processor = Processor(tile_grid, tileset, backend)
        processor.function_inputs = tile_grid.function_input
        processor.function_results = tile_grid.function_result
        processor.run()
        return True
    except Exception as exc:
        log(f"Processing error: {exc}")
        return False
