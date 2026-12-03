"""Fixed-width word operations with a matching WebAssembly i32 instruction."""
import operator


def rotate_left(value, count):
    count &= 31
    return (value << count) | (value >> ((-count) & 31))


# Results are normalized to uint32 by the processor at the output port.
I32 = {
    "sub": operator.sub,
    "mul": operator.mul,
    "and": operator.and_,
    "or": operator.or_,
    "xor": operator.xor,
    "shl": lambda value, count: value << (count & 31),
    "shr_u": lambda value, count: value >> (count & 31),
    "rotl": rotate_left,
    "eq": operator.eq,
    "lt_u": operator.lt,
    "popcnt": int.bit_count,
}
