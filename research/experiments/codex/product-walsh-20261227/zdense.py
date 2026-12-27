"""Additional fully connected correction over the paired Product features."""
import numpy as np
from llvmlite import ir
from numba import njit, types
from numba.extending import intrinsic
from zpaired import AVX2, pack as direct_pack

# Each int16 row holds 1024 direct coefficients, one int64 direct constant,
# 32 outgoing coefficients, 32 int32 biases, padding, then 8 KiB of bytes.
BYTE_START = 1136
STRIDE = 5232


def pack(w1, direct, projection, offset, final):
    if (w1.shape != (6145, 1024) or projection.shape != (8, 8, 1024)
            or projection.dtype != np.int8 or offset.shape != (8, 32)
            or offset.dtype != np.int32 or final.shape != (8, 32) or final.dtype != np.int16):
        raise ValueError('dense head shape or precision')
    if projection.min() == -128 or np.abs(offset.astype(np.int64)).max() >= 2**30:
        raise ValueError('dense projection range')
    raw = direct_pack(w1, direct).reshape(8, 1028)
    # Two 8-lane direct sums. Products have been centered on signed zero.
    if np.abs(raw[:, :1024].astype(np.int64).reshape(8, 32, 2, 8, 2)).sum(axis=(1, 4)).max()*32768 >= 2**31:
        raise ValueError('direct partial sum range')
    out = np.zeros((8, STRIDE), np.int16)
    out[:, :1028] = raw
    out[:, 1028:1060] = final
    out[:, 1060:1124].view(np.int32)[:] = offset
    # The pack instruction interleaves 8-value groups within each 128-bit half.
    tiles = projection.reshape(8, 8, 32, 4, 8).transpose(0, 2, 1, 3, 4)
    out[:, BYTE_START:].view(np.int8)[:] = tiles[:, :, :, [0, 2, 1, 3], :].reshape(8, -1)
    return out.ravel()


@intrinsic
def _combined(ctx, us, them, row):
    for a in (us, them, row):
        if a.dtype != types.int16 or a.ndim != 1 or a.layout != 'C':
            raise TypeError('expected contiguous signed 16-bit vectors')
    sig = types.int64(us, them, row)

    def emit(context, b, signature, arguments):
        i8, i16, i32, i64 = (ir.IntType(n) for n in (8, 16, 32, 64))
        bytevec = ir.VectorType(i8, 32)
        words = ir.VectorType(i16, 16)
        short = ir.VectorType(i16, 8)
        vec = ir.VectorType(i32, 8)
        wide = ir.VectorType(i64, 8)

        def const(kind, x):
            return ir.Constant(kind, [x]*kind.count)

        def op(suffix, result, arg):
            name = 'llvm.x86.avx2.'+suffix
            item = b.module.globals.get(name)
            if item is None:
                item = ir.Function(b.module, ir.FunctionType(result, [arg, arg]), name=name)
            return lambda x, y: b.call(item, [x, y])

        madd = op('pmadd.wd', vec, words)
        madd8 = op('pmadd.ub.sw', words, bytevec)
        pack8 = op('packuswb', bytevec, words)
        hadd = op('phadd.d', vec, vec)
        hsub = op('phsub.d', vec, vec)

        def load(ptr, index, kind=words):
            return b.load(b.bitcast(b.gep(ptr, [index]), kind.as_pointer()), align=2)

        def clip(v):
            z = const(v.type, 0)
            ceiling = const(v.type, 255)
            v = b.select(b.icmp_signed('>', v, z), v, z)
            return b.select(b.icmp_signed('<', v, ceiling), v, ceiling)

        first, second, w = [context.make_array(t)(context, b, value=v).data
                            for t, v in zip(signature.args, arguments)]
        begin = b.block
        loop = b.append_basic_block('tile')
        finish = b.append_basic_block('reduce')
        b.branch(loop)
        b.position_at_end(loop)
        idx = b.phi(i64)
        idx.add_incoming(i64(0), begin)
        sums = [b.phi(vec) for j in range(10)]
        for s in sums:
            s.add_incoming(const(vec, 0), begin)
        src = b.select(b.icmp_unsigned('<', idx, i64(512)), first, second)
        base = b.and_(idx, i64(511))
        prod, result = [], []
        for j in (0, 1):
            index = b.add(base, i64(16*j))
            a = clip(load(src, index))
            c = clip(load(src, b.add(index, i64(512))))
            p = b.mul(a, c)
            q = b.xor(p, const(words, -32768))
            y = madd(q, load(w, b.add(idx, i64(16*j))))
            result.append(b.add(sums[j], y))
            prod.append(b.lshr(p, const(words, 9)))
        inputs = pack8(prod[0], prod[1])
        tile = b.gep(w, [b.shl(idx, i64(2))])
        for j in range(8):
            proj = load(tile, i64(BYTE_START+16*j), bytevec)
            hh = madd8(inputs, proj)
            result.append(b.add(sums[j+2], madd(hh, const(words, 1))))
        for s, v in zip(sums, result):
            s.add_incoming(v, loop)
        nxt = b.add(idx, i64(32))
        idx.add_incoming(nxt, loop)
        b.cbranch(b.icmp_unsigned('<', nxt, i64(1024)), loop, finish)

        b.position_at_end(finish)
        # The pack interleaves 8-value groups in order 0,2,1,3. The
        # first horizontal add forms one sum per group per projection.
        # For each of eight rows expose four orthogonal signed sums.
        r = result[2:]
        subtotal = [hadd(r[i], r[i+1]) for i in (0, 2, 4, 6)]
        total = b.add(b.sext(result[0], wide), b.sext(result[1], wide))
        for group, op2 in enumerate((hadd, hsub)):
            x = op2(subtotal[0], subtotal[1])
            y = op2(subtotal[2], subtotal[3])
            lo = b.shuffle_vector(x, y, ir.Constant(vec, [0,1,2,3,8,9,10,11]))
            hi = b.shuffle_vector(x, y, ir.Constant(vec, [4,5,6,7,12,13,14,15]))
            for j, v in enumerate((b.add(lo, hi), b.sub(lo, hi))):
                index = 2*group+j
                bias = load(w, i64(1060+16*index), vec)
                u = b.add(v, b.add(bias, const(vec, 64)))
                h = clip(b.ashr(u, const(vec, 7)))
                weights = b.sext(load(w, i64(1028+8*index), short), vec)
                adj = b.mul(b.mul(h, h), weights)
                total = b.add(total, b.sext(adj, wide))
        ans = i64(0)
        for j in range(8):
            ans = b.add(ans, b.extract_element(total, i32(j)))
        return ans
    return sig, emit


@njit
def scalar(us, them, row):
    total = row.view(np.int64)[256]
    bias = row.view(np.int32)
    proj = row.view(np.int8)
    for j in range(32):
        v = np.int64(bias[530+j])
        for k in range(1024):
            local = k & 511
            src = us if k < 512 else them
            p = min(255, max(0, int(src[local]))) * min(255, max(0, int(src[local+512])))
            if j == 0:
                total += (p-32768) * row[k]
            slot = (k & 7) + ((k & 8) << 1) + ((k & 16) >> 1)
            factor = (p >> 9)*proj[2*BYTE_START + 256*(k >> 5) + 32*(j & 7) + slot]
            overlap = (j >> 3) & (k >> 3)
            v += -factor if overlap == 1 or overlap == 2 else factor
        h = min(255, max(0, (v+64) >> 7))
        total += h*h*row[1028+j]
    return total


@njit(inline='always')
def paired(us, them, row, h):
    if h != 1024 or us.size < h or them.size < h or row.size != STRIDE:
        raise ValueError('dense output length')
    if AVX2:
        return row.view(np.int64)[256] + _combined(us, them, row)
    return scalar(us, them, row)
