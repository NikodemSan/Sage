"""Second output layer: eight units per piece-count head over all H products.

score += sum_j final[j] * clip((offset[j] + products.projection[j] + 64) >> 7, 0, 255)**2
Products are floor(a*c/512), 0..127. The units match the direct sum (QA*QA*QB)."""

import os

import numpy as np
from llvmlite import binding, ir
from numba import config, njit, types
from numba.extending import intrinsic
from netconfig import H, N, BYTE
from zpaired import AVX2, PLAIN, pack as direct_pack

FINAL, OFFSET, BYTES, STRIDE = (
    H + 4,
    H + 12,
    H + 32,
    5 * H + 32,
)  # int16 cells in one head


def _vnni():
    """One instruction for the byte products (Zen 4, Ice Lake). Same integers: 127 * 127 * 2 fits int16."""
    try:
        have = binding.get_host_cpu_features()
    except RuntimeError:
        return False
    return bool(AVX2 and have.get("avx512vnni", False) and have.get("avx512vl", False))


SKIP = BYTE and H == 1536
VNNI = _vnni() and os.environ.get("SAGE_VNNI", "1") == "1"


def _dot():
    if config.CPU_NAME is not None or config.CPU_FEATURES is not None:
        return False
    try:
        # LLVM lists no features on macOS. Every Apple M chip has the instruction.
        return bool(
            binding.get_host_cpu_features().get("dotprod", False)
        ) or binding.get_host_cpu_name().startswith("apple-m")
    except RuntimeError:  # unknown processor: the generic vector head is still exact
        return False


SDOT = not PLAIN and _dot() and not AVX2


def pack(w1, direct, projection, offset, final):
    if (
        projection.shape != (N, 8, H)
        or projection.dtype != np.int8
        or projection.min() == -128
        or offset.shape != (N, 8)
        or offset.dtype != np.int32
        or np.abs(offset.astype(np.int64)).max() >= 2**29
        or final.shape != (N, 8)
        or final.dtype != np.int16
    ):
        raise ValueError("dense head shape or range")
    out = np.zeros((N, STRIDE), np.int16)
    out[:, : H + 4] = direct_pack(w1, direct).reshape(N, H + 4)
    out[:, FINAL : FINAL + 8] = final
    out[:, OFFSET : OFFSET + 16].view(np.int32)[:] = offset
    # Blocks of 32 inputs, eight units in turn. packuswb leaves groups of eight in the order 0 2 1 3.
    tiles = projection.reshape(N, 8, H // 32, 4, 8).transpose(0, 2, 1, 3, 4)
    if AVX2:
        tiles = tiles[:, :, :, [0, 2, 1, 3]]
    out[:, BYTES:].view(np.int8)[:] = tiles.reshape(N, -1)
    return out.ravel()


@intrinsic
def _head(ctx, us, them, row):
    """Direct sum and the eight squared units from one pass over both perspectives."""
    sig = types.int64(us, them, row)

    def emit(context, b, signature, arguments):
        i8, i16, i32, i64 = (ir.IntType(k) for k in (8, 16, 32, 64))
        words = ir.VectorType(i16, 16)
        ints = ir.VectorType(i32, 16)
        width = 8 if AVX2 else 4
        acc = ir.VectorType(i32, width)
        bytes_ = ir.VectorType(i8, 32 if AVX2 else 16)
        const = lambda t, x: ir.Constant(t, [x] * t.count)

        def fn(name, res, args):
            f = b.module.globals.get(name) or ir.Function(
                b.module, ir.FunctionType(res, args), name=name
            )
            return lambda *x: b.call(f, x)

        if AVX2:
            madd = fn("llvm.x86.avx2.pmadd.wd", acc, [words] * 2)
            madd8 = fn("llvm.x86.avx2.pmadd.ub.sw", words, [bytes_] * 2)
            pack8 = fn("llvm.x86.avx2.packuswb", bytes_, [words] * 2)
            if VNNI:
                dot8 = fn("llvm.x86.avx512.vpdpbusd.256", acc, [acc] * 3)
        elif SDOT:
            sdot = fn("llvm.aarch64.neon.sdot.v4i32.v16i8", acc, [acc, bytes_, bytes_])
        first, second, w = [
            context.make_array(t)(context, b, value=v).data
            for t, v in zip(signature.args, arguments)
        ]
        wb = b.bitcast(b.gep(w, [i64(BYTES)]), i8.as_pointer())
        load = lambda base, k, kind=words: b.load(
            b.bitcast(b.gep(base, [k]), kind.as_pointer()), align=1
        )

        def clip(v):
            v = b.select(b.icmp_signed(">", v, const(words, 0)), v, const(words, 0))
            return b.select(
                b.icmp_signed("<", v, const(words, 255)), v, const(words, 255)
            )

        direct = acc if AVX2 else ints
        units = [const(acc, 0)] * 8
        total = i64(0)
        for side, src in enumerate((first, second)):
            begin = b.block
            loop = b.append_basic_block("tile")
            done = b.append_basic_block("done")
            b.branch(loop)
            b.position_at_end(loop)
            i = b.phi(i64)
            i.add_incoming(i64(0), begin)
            s = [b.phi(direct) for _ in range(2)]
            v = [b.phi(acc) for _ in range(8)]
            for x in s:
                x.add_incoming(const(direct, 0), begin)
            for x, y in zip(v, units):
                x.add_incoming(y, begin)
            prod, ns = [], []
            for j in range(2):
                k = b.add(i, i64(16 * j))
                p = b.mul(clip(load(src, k)), clip(load(src, b.add(k, i64(H // 2)))))
                q = b.xor(p, const(words, -32768))
                c = load(w, b.add(k, i64(H // 2 * side)))
                ns.append(
                    b.add(
                        s[j],
                        madd(q, c) if AVX2 else b.mul(b.sext(q, ints), b.sext(c, ints)),
                    )
                )
                prod.append(b.lshr(p, const(words, 9)))
            xs = [pack8(*prod)] if AVX2 else [b.trunc(p, bytes_) for p in prod]
            at = b.shl(b.add(i, i64(H // 2 * side)), i64(3))
            nv = []
            # Atlas only: bypass the projection tile when all 32 high bytes are zero.
            if SKIP:
                old = b.block
                compute = b.append_basic_block("active")
                join = b.append_basic_block("merge")
                zero = b.icmp_unsigned(
                    "==", b.bitcast(b.or_(*prod), ir.IntType(256)), ir.IntType(256)(0)
                )
                b.cbranch(zero, join, compute)
                b.position_at_end(compute)
            for j in range(8):
                u = v[j]
                for q, x in enumerate(xs):
                    c = load(wb, b.add(at, i64(32 * j + 16 * q)), bytes_)
                    if VNNI:
                        u = dot8(u, b.bitcast(x, acc), b.bitcast(c, acc))
                    elif AVX2:
                        u = b.add(u, madd(madd8(x, c), const(words, 1)))
                    elif SDOT:
                        u = sdot(u, x, c)
                    else:
                        m = b.mul(b.sext(x, ints), b.sext(c, ints))
                        for g in range(4):
                            u = b.add(
                                u,
                                b.shuffle_vector(
                                    m,
                                    m,
                                    ir.Constant(
                                        acc, [4 * g, 4 * g + 1, 4 * g + 2, 4 * g + 3]
                                    ),
                                ),
                            )
                nv.append(u)
            if SKIP:
                b.branch(join)
                b.position_at_end(join)
                for j in range(8):
                    phi = b.phi(acc)
                    phi.add_incoming(v[j], old)
                    phi.add_incoming(nv[j], compute)
                    nv[j] = phi
            for x, y in zip(s + v, ns + nv):
                x.add_incoming(y, b.block)
            n = b.add(i, i64(32))
            i.add_incoming(n, b.block)
            b.cbranch(b.icmp_unsigned("<", n, i64(H // 2)), loop, done)
            b.position_at_end(done)
            wide = ir.VectorType(i64, direct.count)
            t = b.add(b.sext(ns[0], wide), b.sext(ns[1], wide))
            for k in range(direct.count):
                total = b.add(total, b.extract_element(t, i32(k)))
            units = nv
        sums = []
        for u in units:
            x = u
            t = i32(0)
            if AVX2:
                x = b.add(
                    b.shuffle_vector(
                        u, u, ir.Constant(ir.VectorType(i32, 4), [0, 1, 2, 3])
                    ),
                    b.shuffle_vector(
                        u, u, ir.Constant(ir.VectorType(i32, 4), [4, 5, 6, 7])
                    ),
                )
            for k in range(4):
                t = b.add(t, b.extract_element(x, i32(k)))
            sums.append(t)
        eight = ir.VectorType(i32, 8)
        z = ir.Constant(eight, ir.Undefined)
        for j, t in enumerate(sums):
            z = b.insert_element(z, t, i32(j))
        z = b.ashr(
            b.add(b.add(z, load(w, i64(OFFSET), eight)), const(eight, 64)),
            const(eight, 7),
        )
        z = b.select(b.icmp_signed(">", z, const(eight, 0)), z, const(eight, 0))
        z = b.select(b.icmp_signed("<", z, const(eight, 255)), z, const(eight, 255))
        f = b.sext(load(w, i64(FINAL), ir.VectorType(i16, 8)), eight)
        l = ir.VectorType(i64, 8)
        y = b.sext(b.mul(b.mul(z, z), f), l)
        for j in range(8):
            total = b.add(total, b.extract_element(y, i32(j)))
        return total

    return sig, emit


@njit(cache=False, inline="always")
def output(us, them, row):
    """Complete network output in units of QA*QA*QB. Rows and channels are contiguous int16."""
    if PLAIN:
        return reference(us, them, row)
    return row[: H + 4].view(np.int64)[H // 4] + _head(us, them, row)


@njit
def reference(us, them, row):
    """Slow scalar version for checks."""
    total = row[: H + 4].view(np.int64)[H // 4]
    bias = row[OFFSET : OFFSET + 16].view(np.int32)
    table = row[BYTES:STRIDE].view(np.int8)
    for j in range(8):
        v = np.int64(bias[j])
        for k in range(H):
            a = us if k < H // 2 else them
            m = k % (H // 2)
            p = min(255, max(0, int(a[m]))) * min(255, max(0, int(a[m + H // 2])))
            if j == 0:
                total += (p - 32768) * row[k]
            g = (k & 31) >> 3
            if AVX2:
                g = (0, 2, 1, 3)[g]
            v += (p >> 9) * table[(k >> 5) * 256 + 32 * j + 8 * g + (k & 7)]
        h = min(255, max(0, (v + 64) >> 7))
        total += h * h * row[FINAL + j]
    return total
