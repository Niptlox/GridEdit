"""Lower a compiled uint32 circuit to one WebAssembly function per layout."""
from functools import lru_cache
from struct import Struct

from .word_ops import I32


@lru_cache(maxsize=1)
def engine():
    from wasmtime import Engine
    return Engine()


def constant(value):
    return f"(i32.const {value})"


def combine(op, args, identity):
    if not args:
        return constant(identity)
    # Flat stack instructions also work for very wide wire networks.
    return " ".join([args[0], *(f"{arg} i32.{op}" for arg in args[1:])])


class UnsupportedOperation(Exception):
    pass


class Layout:
    def __init__(self):
        self.size = 0
        self.functions = []
        self.call_count = 0
        self.sources = []
        self.indicators = []
        self.fields = {}

    def allocate(self, size):
        address = self.size
        self.size += size
        return constant(address)


def emit(plan, layout, name, arguments, results):
    """Emit one callable Wasm function with private state for this placement."""
    slots = {}
    for pos, history in plan.state.items():
        length = len(history)
        slots[pos] = layout.allocate(4 * length)
        if length > 1:
            slots[pos] += f" local.get $tick i64.const {length} i64.rem_u i32.wrap_i64 i32.const 4 i32.mul i32.add"

    ports = [port for outputs in plan.outputs.values() for port in outputs]
    names = {port: f"$v{i}" for i, port in enumerate(ports)}

    def output(pos):
        return names[plan.outputs[pos][0]]

    code = []
    for pos, slot in slots.items():
        code.append(f"{slot} i32.load local.set {output(pos)}")
        if pos in plan.register_indicators:
            address = layout.size
            code.append(f"{layout.allocate(4)} local.get {output(pos)} i32.store")
            layout.indicators.append((address, plan.register_indicators[pos]))
    for pos, period in plan.clock.items():
        code.append(f"local.get $tick i64.const {period} i64.div_u "
                    f"i32.wrap_i64 i32.const 1 i32.and i32.eqz local.set {output(pos)}")

    def net_value(drivers):
        if not drivers:
            return constant(0)
        # Match the reference simulator's first-nonzero driver rule for shared wires.
        lines = [f"local.get {names[drivers[0]]}"]
        for driver in drivers[1:]:
            lines.append(f"local.tee $pick local.get {names[driver]} local.get $pick select")
        return " ".join(lines)

    def bit(value):
        return f"{value} i32.eqz i32.eqz"

    for pos in plan.order:
        prop = plan.tileset.get_properties(plan.field[pos][0])
        op = prop.get("op", prop.get("wasm_op"))
        args = [net_value(net) for net in plan.inputs[pos]]
        if prop.get("is_function"):
            from .processing import Processor
            field = prop["field"]
            child = Processor(field, plan.tileset, ancestors=plan.ancestors)
            layout.fields[field] = field.revision
            layout.call_count += 1
            child_name = f"$f{layout.call_count}"
            emit(child, layout, child_name, prop["input"], prop["output"])
            code.extend(["local.get $tick", *args, f"call {child_name}"])
            for port in reversed(plan.outputs[pos]):
                code.append(f"local.set {names[port]}")
            continue
        if op == "argument":
            port = prop["port"]
            if arguments is None:
                address = layout.size
                result = f"{layout.allocate(4)} i32.load"
                layout.sources.append((address, plan.operations[pos]))
            else:
                result = f"local.get $arg{port}" if port in arguments else constant(0)
        elif op == "result":
            port = prop["port"]
            if results is None:
                address = layout.size
                code.append(f"{layout.allocate(4)} {args[0]} i32.store")
                layout.indicators.append((address, plan.operations[pos]))
            elif port in results:
                code.append(f"{args[0]} local.set $res{port}")
            continue
        elif op == "source":
            address = layout.size
            result = f"{layout.allocate(4)} i32.load"
            layout.sources.append((address, plan.operations[pos]))
        elif op == "pixel":
            first, second = plan.outputs[pos]
            code.append(f"{args[0]} local.set {names[first]}")
            code.append(f"{args[1]} local.set {names[second]}")
            address = layout.size
            code.append(f"{layout.allocate(4)} local.get {names[first]} i32.const 1 i32.eq "
                        f"local.get {names[second]} i32.const 1 i32.eq i32.and i32.store")
            layout.indicators.append((address, plan.pixel_indicators[pos]))
            continue
        elif op in ("indicator", "word_indicator"):
            address = layout.size
            code.append(f"{layout.allocate(4)} {args[0]} i32.store")
            layout.indicators.append((address, plan.operations[pos]))
            continue
        elif op and op.startswith("i32.") and op[4:] in I32:
            result = " ".join([*args, op])
        elif op == "div_safe":
            result = f"{args[1]} i32.eqz if (result i32) i32.const 0 else {args[0]} {args[1]} i32.div_u end"
        elif op == "absdiff":
            result = f"{args[0]} {args[1]} i32.lt_u if (result i32) {args[1]} {args[0]} i32.sub else {args[0]} {args[1]} i32.sub end"
        elif op == "mask_word":
            result = f"{args[0]} i32.const 0 {args[1]} select"
        elif op == "bit_not":
            result = f"{args[0]} i32.const -1 i32.xor"
        elif op == "mux":
            result = f"{args[1]} {args[0]} {args[2]} select"
        elif op == "demux":
            first, second = plan.outputs[pos]
            code.append(f"i32.const 0 {args[0]} {args[1]} select local.set {names[first]}")
            code.append(f"{args[0]} i32.const 0 {args[1]} select local.set {names[second]}")
            continue
        elif op == "copy":
            result = args[0]
        elif op == "not":
            result = f"{args[0]} i32.eqz"
        elif op == "add":
            result = combine("add", args, 0)
        elif op == "pack":
            shifted = [f"{bit(arg)} i32.const {i} i32.shl" for i, arg in enumerate(args)]
            result = combine("or", shifted, 0)
        elif op == "unpack":
            for i, port in enumerate(plan.outputs[pos]):
                code.append(f"{args[0]} i32.const {i} i32.shr_u i32.const 1 i32.and local.set {names[port]}")
            continue
        elif op in {"and", "or", "xor"}:
            result = combine(op, [bit(arg) for arg in args], int(op == "and"))
        else:
            raise UnsupportedOperation(op)
        code.append(f"{result} local.set {output(pos)}")

    for pos, slot in slots.items():
        args = [net_value(net) for net in plan.inputs[pos]]
        if pos in plan.reset_cells:
            value = f"local.get {output(pos)} {bit(args[0])} i32.or {args[1]} i32.eqz i32.and"
        elif len(args) == 2:
            value = f"{args[0]} local.get {output(pos)} {args[1]} select"
        else:
            value = args[0]
        code.append(f"{slot} {value} i32.store")

    locals_wat = "(local $pick i32) " + " ".join(f"(local {name} i32)" for name in names.values())
    params = " ".join(f"(param $arg{port} i32)" for port in arguments or ())
    returns = " ".join("(result i32)" for port in results or ())
    locals_wat += " " + " ".join(f"(local $res{port} i32)" for port in results or ())
    code.extend(f"local.get $res{port}" for port in results or ())
    export = '(export "step")' if arguments is None else ""
    layout.functions.append(f"(func {name} {export} (param $tick i64) {params} {returns} {locals_wat} "
                            + "\n".join(code) + ")")


def build(plan):
    try:
        from wasmtime import Store, Module, Instance
    except ImportError:
        return None
    layout = Layout()
    try:
        emit(plan, layout, "$root", None, None)
    except UnsupportedOperation:
        return None
    pages = max(1, (layout.size + 65535) // 65536)
    wat = f'(module (memory (export "io") {pages}) ' + "\n".join(layout.functions) + ")"
    store = Store(engine())
    exports = Instance(store, Module(engine(), wat), []).exports(store)
    memory, step = exports["io"], exports["step"]
    plan.body_revisions = layout.fields
    buffer = memory.get_buffer_ptr(store)
    word = Struct("<I")

    def advance(tick):
        for address, read in layout.sources:
            word.pack_into(buffer, address, read(()))
        step(store, tick)
        for address, write in layout.indicators:
            value, = word.unpack_from(buffer, address)
            write([value])

    return advance
