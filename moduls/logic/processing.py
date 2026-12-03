"""Compile grid connections once, then advance all sequential blocks together."""
from collections import deque
from graphlib import CycleError, TopologicalSorter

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
    def __init__(self, field, tileset, backend="python"):
        self.field = field
        self.tileset = tileset
        self.revision = field.revision
        self.tick = 0
        self.state = {}
        self.reset_cells = set()
        self.children = {}
        self.inputs = {}
        self.outputs = {}
        self.operations = {}
        self.clock = {}
        self.function_inputs = {}
        self.function_results = {}
        self.compile()
        self.requested_backend = backend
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

    def operation(self, pos, key, rotation, prop):
        if key in ("input_on", "input_off"):
            return lambda _: self.field[pos][0] == "input_on"
        if prop.get("is_function"):
            def call(inputs):
                child = self.children.get(pos)
                field = prop["field"]
                if child is None or child.revision != field.revision:
                    child = self.children[pos] = Processor(field, self.tileset)
                child.function_inputs = dict(zip(prop["input"], inputs))
                child.run()
                return [child.function_results.get(port, False) for port in prop["output"]]
            return call

        def switch(key):
            if self.field[pos][0] != key:
                self.field[pos] = key, rotation

        return eval(prop["processing"], {
            "any_v": any,
            "pack": pack,
            "unpack": unpack,
            "all_v": all,
            "switch": switch,
            "get_input": lambda port: uint32(self.function_inputs.get(port, 0)),
            "set_result": lambda port, value: self.function_results.__setitem__(port, value),
        })

    def run(self):
        if self.native_step is not None:
            self.native_step(self.tick)
            self.tick += 1
            return
        values = {}
        for pos, history in self.state.items():
            values[self.outputs[pos][0]] = history[0]
        for pos, period in self.clock.items():
            values[self.outputs[pos][0]] = (self.tick // period) % 2 == 0
        for pos in self.order:
            args = [signal(values, net) for net in self.inputs[pos]]
            result = self.operations[pos](args[0] if len(args) == 1 else args)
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
