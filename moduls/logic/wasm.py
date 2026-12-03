"""Lower a compiled boolean circuit to one WebAssembly function per layout."""
from functools import lru_cache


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


def build(plan):
    """Return a native tick runner, or None for circuits with Python-only blocks."""
    ops = {}
    for pos in plan.order:
        key = plan.field[pos][0]
        op = plan.tileset.get_properties(key).get("wasm_op")
        if op not in {"input", "lamp", "copy", "not", "and", "or", "xor"}:
            return None
        ops[pos] = op
    try:
        from wasmtime import Store, Module, Instance
    except ImportError:
        return None

    inputs = [p for p, op in ops.items() if op == "input"]
    lamps = [p for p, op in ops.items() if op == "lamp"]
    # Linear memory starts with the I/O buffer, then one ring per stateful block.
    address = {p: i for i, p in enumerate(inputs + lamps)}
    end = len(address)
    slots = {}
    for pos, history in plan.state.items():
        length = len(history)
        slots[pos] = constant(end)
        if length > 1:
            slots[pos] += f" local.get $tick i64.const {length} i64.rem_u i32.wrap_i64 i32.add"
        end += length

    names = {pos: f"$v{i}" for i, pos in enumerate(plan.outputs)}
    code = []
    for pos, slot in slots.items():
        code.append(f"{slot} i32.load8_u local.set {names[pos]}")
    for pos, period in plan.clock.items():
        code.append(f"local.get $tick i64.const {period} i64.div_u "
                    f"i32.wrap_i64 i32.const 1 i32.and i32.eqz local.set {names[pos]}")

    def arguments(pos):
        return [combine("or", [f"local.get {names[p]}" for p, side in drivers], 0)
                for drivers in plan.inputs[pos]]

    for pos in plan.order:
        op = ops[pos]
        args = arguments(pos)
        if op == "input":
            result = f"{constant(address[pos])} i32.load8_u"
        elif op == "lamp":
            code.append(f"{constant(address[pos])} {args[0]} i32.store8")
            continue
        elif op == "copy":
            result = args[0]
        elif op == "not":
            result = f"{args[0]} i32.eqz"
        else:
            result = combine(op, args, int(op == "and"))
        code.append(f"{result} local.set {names[pos]}")

    for pos, slot in slots.items():
        args = arguments(pos)
        if pos in plan.reset_cells:
            value = f"local.get {names[pos]} {args[0]} i32.or {args[1]} i32.eqz i32.and"
        elif len(args) == 2:
            value = f"{args[0]} local.get {names[pos]} {args[1]} select"
        else:
            value = args[0]
        code.append(f"{slot} {value} i32.store8")

    locals_wat = " ".join(f"(local {name} i32)" for name in names.values())
    pages = max(1, (end + 65535) // 65536)
    wat = (f'(module (memory (export "io") {pages}) '
           f'(func (export "step") (param $tick i64) {locals_wat}\n' + "\n".join(code) + "))")
    store = Store(engine())
    module = Module(engine(), wat)
    exports = Instance(store, module, []).exports(store)
    step, memory = exports["step"], exports["io"]
    field = plan.field

    def advance(tick):
        if inputs:
            memory.write(store, bytes(field[p][0] == "input_on" for p in inputs))
        step(store, tick)
        if lamps:
            values = memory.read(store, len(inputs), len(inputs) + len(lamps))
            for pos, value in zip(lamps, values):
                key, rotation = field[pos]
                new_key = "lamp_on" if value else "lamp_off"
                if new_key != key:
                    field[pos] = new_key, rotation

    return advance
