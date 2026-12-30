"""Integer paired network output. Exactly the same units as the original dot.

For a clipped pair a,c the 16-bit product is unsigned. Changing bit 15
subtracts 32768 in signed arithmetic. This lets us use signed pairwise
multiply-adds. The constant at the back of each row restores the offset
and adds the original output bias. Four separate sums limit partial ranges.
"""
import numpy as np
from llvmlite import binding, ir
from numba import config, njit, types
from numba.extending import intrinsic


def _avx2():
    if config.CPU_NAME is not None or config.CPU_FEATURES is not None:
        return False
    try:
        return bool(binding.get_host_cpu_features().get('avx2', False))
    except RuntimeError:
        return False


AVX2 = _avx2()


def pack(w1, original):
    """Return eight padded rows, each holding h coefficients and an int64 constant."""
    h = w1.shape[1]
    if (h not in (1024, 2048) or w1.shape != (18433, h)
            or original.shape != (8 * (h + 1),)
            or w1.dtype != np.int16 or original.dtype != np.int16):
        raise ValueError('unexpected paired network')
    bias = w1[-1].astype(np.int64)
    largest = max(abs(int(w1[:-1].min())), abs(int(w1[:-1].max())))
    # Up to 32 pieces, plus two new rows before old rows are removed.
    if 34 * largest + int(np.abs(bias).max()) >= 32768:
        raise ValueError('feature accumulator range')
    raw = original.reshape(8, h + 1).astype(np.int64)
    weights = raw[:, :h]
    # Two perspectives x two 16-wide vectors x eight adjacent pairs.
    lanes = np.abs(weights).reshape(8, 2, -1, 2, 8, 2).sum(axis=(2, 5))
    if lanes.max() * 32768 >= 2**31:
        raise ValueError('output lane range')
    result = np.empty((8, h + 4), dtype=np.int16)
    result[:, :h] = weights
    result.view(np.int64)[:, -1] = 32768 * weights.sum(axis=1) + 65025 * raw[:, h]
    return result.ravel()


@intrinsic
def _centered(ctx, us, them, row, width):
    """Reduce two contiguous i16 channel vectors against one row of i16 weights."""
    for a in (us, them, row):
        if a.dtype != types.int16 or a.ndim != 1 or a.layout != 'C':
            raise TypeError('expected contiguous signed 16-bit vectors')
    if width != types.int64:
        raise TypeError('expected signed 64-bit length')
    sig = types.int64(us, them, row, width)

    def emit(context, builder, signature, values):
        b = builder
        i16, i32, i64 = (ir.IntType(n) for n in (16, 32, 64))
        words = ir.VectorType(i16, 16)
        pairs = ir.VectorType(i32, 8)
        wide = ir.VectorType(i64, 8)
        zero = ir.Constant(words, [0] * 16)
        ceiling = ir.Constant(words, [255] * 16)
        flip = ir.Constant(words, [-32768] * 16)
        name = 'llvm.x86.avx2.pmadd.wd'
        madd = b.module.globals.get(name)
        if madd is None:
            madd = ir.Function(b.module, ir.FunctionType(pairs, [words, words]), name=name)

        def load(ptr, index):
            ptr = b.gep(ptr, [index])
            return b.load(b.bitcast(ptr, words.as_pointer()), align=2)

        def clip(v):
            v = b.select(b.icmp_signed('>', v, zero), v, zero)
            return b.select(b.icmp_signed('<', v, ceiling), v, ceiling)

        white, black, weights = [
            context.make_array(t)(context, b, value=v).data
            for t, v in zip(signature.args[:3], values[:3])
        ]
        half = b.lshr(values[3], i64(1))
        start = b.block
        loop = b.append_basic_block('paired')
        finish = b.append_basic_block('finish')
        b.branch(loop)
        b.position_at_end(loop)
        index = b.phi(i64)
        index.add_incoming(i64(0), start)
        sums = [b.phi(pairs) for _ in range(4)]
        for s in sums:
            s.add_incoming(ir.Constant(pairs, [0] * 8), start)

        updates = []
        for side, ptr in enumerate((white, black)):
            for part in range(2):
                k = b.add(index, i64(16 * part))
                high = b.add(k, half)
                u = clip(load(ptr, k))
                v = clip(load(ptr, high))
                signed = b.xor(b.mul(u, v), flip)
                weight = load(weights, high if side else k)
                pair = b.call(madd, [signed, weight])
                s = sums[2 * side + part]
                updated = b.add(s, pair)
                s.add_incoming(updated, loop)
                updates.append(updated)
        nxt = b.add(index, i64(32))
        index.add_incoming(nxt, loop)
        b.cbranch(b.icmp_unsigned('<', nxt, half), loop, finish)

        b.position_at_end(finish)
        total = ir.Constant(wide, [0] * 8)
        for partial in updates:
            total = b.add(total, b.sext(partial, wide))
        answer = i64(0)
        for lane in range(8):
            answer = b.add(answer, b.extract_element(total, i32(lane)))
        return answer

    return sig, emit


NEON = (not AVX2) and binding.get_process_triple().startswith(('arm64', 'aarch64'))


@intrinsic
def _wide(ctx, us, them, row, width):
    """Same reduction for processors without AVX2: widening multiplies on 8-wide vectors."""
    sig = types.int64(us, them, row, width)

    def emit(context, builder, signature, values):
        b = builder
        i16, i32, i64 = (ir.IntType(n) for n in (16, 32, 64))
        words, ints, wide = ir.VectorType(i16, 8), ir.VectorType(i32, 8), ir.VectorType(i64, 8)
        zero, ceiling, flip = (ir.Constant(words, [v] * 8) for v in (0, 255, -32768))

        def load(ptr, index):
            return b.load(b.bitcast(b.gep(ptr, [index]), words.as_pointer()), align=2)

        def clip(v):
            v = b.select(b.icmp_signed('>', v, zero), v, zero)
            return b.select(b.icmp_signed('<', v, ceiling), v, ceiling)

        white, black, weights = [context.make_array(t)(context, b, value=v).data
                                 for t, v in zip(signature.args[:3], values[:3])]
        half = b.lshr(values[3], i64(1))
        start = b.block
        loop, finish = b.append_basic_block('wide'), b.append_basic_block('done')
        b.branch(loop)
        b.position_at_end(loop)
        index = b.phi(i64)
        index.add_incoming(i64(0), start)
        sums = [b.phi(ints) for _ in range(4)]
        for s in sums:
            s.add_incoming(ir.Constant(ints, [0] * 8), start)
        updates = []
        for side, ptr in enumerate((white, black)):
            for part in range(2):
                k = b.add(index, i64(8 * part))
                high = b.add(k, half)
                signed = b.xor(b.mul(clip(load(ptr, k)), clip(load(ptr, high))), flip)
                product = b.mul(b.sext(signed, ints), b.sext(load(weights, high if side else k), ints))
                s = sums[2 * side + part]
                updated = b.add(s, product)
                s.add_incoming(updated, loop)
                updates.append(updated)
        nxt = b.add(index, i64(16))
        index.add_incoming(nxt, loop)
        b.cbranch(b.icmp_unsigned('<', nxt, half), loop, finish)
        b.position_at_end(finish)
        total = ir.Constant(wide, [0] * 8)
        for partial in updates:
            total = b.add(total, b.sext(partial, wide))
        answer = i64(0)
        for lane in range(8):
            answer = b.add(answer, b.extract_element(total, i32(lane)))
        return answer

    return sig, emit


@njit(inline='always')
def scalar(us, them, row, h):
    """Portable calculation in signed 64 bits with the same packed constant."""
    half = h // 2
    total = row.view(np.int64)[h // 4]
    for k in range(half):
        a = min(255, max(0, us[k]))
        b = min(255, max(0, them[k]))
        c = min(255, max(0, us[k + half]))
        d = min(255, max(0, them[k + half]))
        total += (a*c - 32768) * row[k] + (b*d - 32768) * row[k+half]
    return total


@njit(inline='always')
def paired(us, them, row, h):
    # Guard all inputs to the vector loop, including the final 64-bit constant.
    if (h != 1024 and h != 2048) or us.size < h or them.size < h or row.size != h+4:
        raise ValueError('paired output length')
    if AVX2:
        return row.view(np.int64)[h // 4] + _centered(us, them, row, np.int64(h))
    if NEON:
        return row.view(np.int64)[h // 4] + _wide(us, them, row, np.int64(h))
    return scalar(us, them, row, h)
