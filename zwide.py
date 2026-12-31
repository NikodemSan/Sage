"""Second layer with 16 (or 8) units, products read sparsely, and an optional third layer of 32 units.

z_j = clip((offset_j + sum_k (p_k >> 9) * projection_jk + 64) >> 7, 0, 255), p = the clipped channel products.
score = direct sum + sum_j final_j * z_j**2 + QA*QA*QB * sum_i e_i * clip(db_i + sum_f d_if * y_f, 0, 1), y = (z/255, (z/255)**2).
About three quarters of the groups of four products are zero. Their indices are never visited."""

import os

import numpy as np
from llvmlite import binding, ir
from numba import config, njit, types
from numba.extending import intrinsic
import netconfig
from netconfig import H, N
from zpaired import AVX2, PLAIN, pack as direct_pack
from zdense import VNNI

UNITS, DEEP = getattr(netconfig, "UNITS", 8), getattr(netconfig, "DEEP", 0)


def _wide_registers():
    """64-byte registers with byte products and packed index stores (Zen 4, Ice Lake and later)."""
    if not (AVX2 and VNNI) or H % 128 or UNITS not in (8, 16):
        return False
    if config.CPU_NAME is not None or config.CPU_FEATURES is not None:
        return False
    try:
        have = binding.get_host_cpu_features()
    except RuntimeError:
        return False
    return all(have.get(k, False) for k in ("avx512bw", "avx512vbmi2", "avx512vnni"))


CHAINS = 8  # groups added at a time, each in its own sum
WIDE = _wide_registers() and os.environ.get("SAGE_WIDE", "1") == "1"
PLAIN8 = UNITS == 8 and not DEEP  # the files of Sage 6
ONE = float(255 * 255 * 4096)
FINAL = H + 4
OFFSET = FINAL + UNITS
BYTES = -(-(OFFSET + 2 * UNITS) // 32) * 32  # tables start on cache lines
FLOATS = BYTES + UNITS * H // 2
# A list of groups is filled up with one group past the table: its products are 0, but it is read.
END = FLOATS + (2 * DEEP * (2 * UNITS + 2) if DEEP else 2 * UNITS)
STRIDE = -(-END // 32) * 32
LUT = np.zeros((256, 8), np.int16)
for _m in range(256):
    _b = [k for k in range(8) if _m >> k & 1]
    LUT[_m, : len(_b)] = _b


def pack(w1, direct, projection, offset, final, d=None, db=None, e=None):
    U = UNITS
    if projection.shape != (N, U, H) or projection.dtype != np.int8 or projection.min() == -128:
        raise ValueError("projection")
    if offset.shape != (N, U) or offset.dtype != np.int32 or np.abs(offset.astype(np.int64)).max() >= 2**29:
        raise ValueError("offset")
    if final.shape != (N, U) or final.dtype != np.int16:
        raise ValueError("final")
    out = np.zeros((N, STRIDE), np.int16)
    out[:, : H + 4] = direct_pack(w1, direct).reshape(N, H + 4)
    out[:, FINAL : FINAL + U] = final
    out[:, OFFSET : OFFSET + 2 * U].view(np.int32)[:] = offset
    # Four consecutive products times all units. packuswb leaves groups of eight in the order 0 2 1 3.
    if WIDE:  # blocks of 64: the two registers of products alternate in groups of eight
        q = projection.reshape(N, U, H // 64, 8, 8)[:, :, :, [0, 4, 1, 5, 2, 6, 3, 7]]
    else:
        q = projection.reshape(N, U, H // 32, 4, 8)
        if AVX2:
            q = q[:, :, :, [0, 2, 1, 3]]
    q = q.reshape(N, U, H // 4, 4).transpose(0, 2, 1, 3)
    out[:, BYTES:FLOATS].view(np.int8)[:] = q.reshape(N, -1)
    if DEEP:
        if d.shape != (N, DEEP, 2 * U) or db.shape != (N, DEEP) or e.shape != (N, DEEP):
            raise ValueError("deep")
        f = np.concatenate((d.transpose(0, 2, 1).reshape(N, -1), db, e), 1).astype(np.float32)
        if not np.isfinite(f).all():
            raise ValueError("deep values")
        out[:, FLOATS:END].view(np.float32)[:] = f
    return out.ravel()


@intrinsic
def _wide(ctx, us, them, row, lut):
    sig = types.int64(us, them, row, lut)

    def emit(context, b, signature, arguments):
        i8, i16, i32, i64, f32 = (*[ir.IntType(k) for k in (8, 16, 32, 64)], ir.FloatType())
        words, acc, bytes_ = ir.VectorType(i16, 16), ir.VectorType(i32, 8), ir.VectorType(i8, 32)
        fl = ir.VectorType(f32, 8)
        const = lambda t, x: ir.Constant(t, [x] * t.count)
        slot = lambda t, n: _alloca(b, t, n)

        def fn(name, res, args):
            f = b.module.globals.get(name) or ir.Function(b.module, ir.FunctionType(res, args), name=name)
            return lambda *x: b.call(f, x)

        madd = fn("llvm.x86.avx2.pmadd.wd", acc, [words] * 2)
        madd8 = fn("llvm.x86.avx2.pmadd.ub.sw", words, [bytes_] * 2)
        pack8 = fn("llvm.x86.avx2.packuswb", bytes_, [words] * 2)
        mask8 = fn("llvm.x86.avx.movmsk.ps.256", i32, [fl])
        pop = fn("llvm.ctpop.i32", i32, [i32])
        fma = fn("llvm.fmuladd.v8f32", fl, [fl] * 3)
        if VNNI:
            dot8 = fn("llvm.x86.avx512.vpdpbusd.256", acc, [acc] * 3)
        first, second, w, table = [
            context.make_array(t)(context, b, value=v).data for t, v in zip(signature.args, arguments)
        ]
        load = lambda base, k, kind=words: b.load(b.bitcast(b.gep(base, [k]), kind.as_pointer()), align=1)

        def clip(v):
            v = b.select(b.icmp_signed(">", v, const(words, 0)), v, const(words, 0))
            return b.select(b.icmp_signed("<", v, const(words, 255)), v, const(words, 255))

        def splat(v, t):
            x = b.insert_element(ir.Constant(t, ir.Undefined), v, i32(0))
            return b.shuffle_vector(x, ir.Constant(t, ir.Undefined), ir.Constant(ir.VectorType(i32, t.count), [0] * t.count))

        prods, found = slot(i8, H + 64), slot(i16, H // 4 + 24)
        half = ir.VectorType(i16, 8)
        total, count = i64(0), i32(0)
        # Pass one: products, the direct sum and the list of groups that are not all zero.
        for side, src in enumerate((first, second)):
            begin = b.block
            loop, done = b.append_basic_block("tile"), b.append_basic_block("done")
            b.branch(loop)
            b.position_at_end(loop)
            i, c = b.phi(i64), b.phi(i32)
            i.add_incoming(i64(0), begin)
            c.add_incoming(count, begin)
            s = [b.phi(acc) for _ in range(2)]
            for x in s:
                x.add_incoming(const(acc, 0), begin)
            prod, ns = [], []
            for j in range(2):
                k = b.add(i, i64(16 * j))
                p = b.mul(clip(load(src, k)), clip(load(src, b.add(k, i64(H // 2)))))
                ns.append(b.add(s[j], madd(b.xor(p, const(words, -32768)), load(w, b.add(k, i64(H // 2 * side))))))
                prod.append(b.lshr(p, const(words, 9)))
            x = pack8(*prod)
            at = b.add(i, i64(H // 2 * side))
            b.store(x, b.bitcast(b.gep(prods, [at]), bytes_.as_pointer()), align=1)
            hit = b.sext(b.icmp_signed("!=", b.bitcast(x, acc), const(acc, 0)), acc)
            m = mask8(b.bitcast(hit, fl))
            ids = b.add(load(table, b.shl(b.zext(m, i64), i64(3)), half), splat(b.trunc(b.lshr(at, i64(2)), i16), half))
            b.store(ids, b.bitcast(b.gep(found, [b.zext(c, i64)]), half.as_pointer()), align=1)
            nc = b.add(c, pop(m))
            n = b.add(i, i64(32))
            i.add_incoming(n, b.block)
            c.add_incoming(nc, b.block)
            for x_, y in zip(s, ns):
                x_.add_incoming(y, b.block)
            b.cbranch(b.icmp_unsigned("<", n, i64(H // 2)), loop, done)
            b.position_at_end(done)
            wide = ir.VectorType(i64, 8)
            t = b.add(b.sext(ns[0], wide), b.sext(ns[1], wide))
            for k in range(8):
                total = b.add(total, b.extract_element(t, i32(k)))
            count = nc
        # Pass two: one broadcast per listed group, four groups at a time in separate sums, because each
        # product instruction would otherwise wait for the one before it. The list is padded with a zero group.
        V, LANES = UNITS // 8, 4
        b.store(const(half, H // 4), b.bitcast(b.gep(found, [b.zext(count, i64)]), half.as_pointer()), align=1)
        b.store(const(bytes_, 0), b.bitcast(b.gep(prods, [i64(H)]), bytes_.as_pointer()), align=1)
        wb = b.bitcast(b.gep(w, [i64(BYTES)]), i8.as_pointer())
        pb = b.bitcast(prods, i32.as_pointer())
        start = [[load(w, i64(OFFSET + 16 * v), acc) if q == 0 else const(acc, 0) for v in range(V)] for q in range(LANES)]
        begin = b.block
        loop, done = b.append_basic_block("group"), b.append_basic_block("groups_done")
        b.cbranch(b.icmp_signed(">", count, i32(0)), loop, done)
        b.position_at_end(loop)
        i = b.phi(i32)
        z = [[b.phi(acc) for _ in range(V)] for _ in range(LANES)]
        nz = []
        for q in range(LANES):
            g = b.zext(b.load(b.gep(found, [b.zext(b.add(i, i32(q)), i64)]), align=2), i64)
            x = splat(b.load(b.gep(pb, [g]), align=1), acc)
            lane = []
            for v in range(V):
                c = load(wb, b.add(b.mul(g, i64(4 * UNITS)), i64(32 * v)), acc)
                if VNNI:
                    lane.append(dot8(z[q][v], x, c))
                else:
                    lane.append(b.add(z[q][v], madd(madd8(b.bitcast(x, bytes_), b.bitcast(c, bytes_)), const(words, 1))))
            nz.append(lane)
        n = b.add(i, i32(LANES))
        i.add_incoming(i32(0), begin)
        i.add_incoming(n, loop)
        for q in range(LANES):
            for v in range(V):
                z[q][v].add_incoming(start[q][v], begin)
                z[q][v].add_incoming(nz[q][v], loop)
        b.cbranch(b.icmp_signed("<", n, count), loop, done)
        b.position_at_end(done)
        end = []
        for v in range(V):
            t = []
            for q in range(LANES):
                a = b.phi(acc)
                a.add_incoming(start[q][v], begin)
                a.add_incoming(nz[q][v], loop)
                t.append(a)
            end.append((t, v))
        end = [b.add(b.add(t[0], t[1]), b.add(t[2], t[3])) for t, _ in end]
        l = ir.VectorType(i64, 8)
        hidden = []
        for v, a in enumerate(end):
            a = b.ashr(b.add(a, const(acc, 64)), const(acc, 7))
            a = b.select(b.icmp_signed(">", a, const(acc, 0)), a, const(acc, 0))
            a = b.select(b.icmp_signed("<", a, const(acc, 255)), a, const(acc, 255))
            hidden.append(a)
            f = b.sext(load(w, i64(FINAL + 8 * v), half), acc)
            y = b.sext(b.mul(b.mul(a, a), f), l)
            for j in range(8):
                total = b.add(total, b.extract_element(y, i32(j)))
        if DEEP:
            fb = b.bitcast(b.gep(w, [i64(FLOATS)]), f32.as_pointer())
            one = [b.fmul(b.sitofp(a, fl), const(fl, 1 / 255)) for a in hidden]
            feats = one + [b.fmul(a, a) for a in one]
            K = DEEP // 8
            r = [load(fb, i64(DEEP * 2 * UNITS + 8 * k), fl) for k in range(K)]
            r2 = [const(fl, 0.0)] * K
            for v, a in enumerate(feats):
                for j in range(8):
                    x = b.shuffle_vector(a, a, ir.Constant(acc, [j] * 8))
                    R = r2 if j & 1 else r
                    for k in range(K):
                        R[k] = fma(x, load(fb, i64(DEEP * (8 * v + j) + 8 * k), fl), R[k])
            r = [b.fadd(x, y) for x, y in zip(r, r2)]
            t = const(fl, 0.0)
            for k in range(K):
                y = b.select(b.fcmp_ordered(">", r[k], const(fl, 0.0)), r[k], const(fl, 0.0))
                y = b.select(b.fcmp_ordered("<", y, const(fl, 1.0)), y, const(fl, 1.0))
                t = fma(y, load(fb, i64(DEEP * (2 * UNITS + 1) + 8 * k), fl), t)
            u = f32(0.0)
            for j in range(8):
                u = b.fadd(u, b.extract_element(t, i32(j)))
            total = b.add(total, b.fptosi(b.fmul(u, f32(ONE)), i64))
        return total

    return sig, emit


@intrinsic
def _wide512(ctx, us, them, row):
    """The same sums as _wide in 64-byte registers. The additions of the third layer keep their order,
    so its rounding is the same too."""
    sig = types.int64(us, them, row)

    def emit(context, b, signature, arguments):
        i1, i8, i16, i32, i64, f32 = (*[ir.IntType(k) for k in (1, 8, 16, 32, 64)], ir.FloatType())
        words, ints, bytes_ = ir.VectorType(i16, 32), ir.VectorType(i32, 16), ir.VectorType(i8, 64)
        few, low = ir.VectorType(i16, 16), ir.VectorType(i32, 8)
        const = lambda t, x: ir.Constant(t, [x] * t.count)

        def fn(name, res, args):
            f = b.module.globals.get(name) or ir.Function(b.module, ir.FunctionType(res, args), name=name)
            return lambda *x: b.call(f, x)

        dot8 = fn("llvm.x86.avx512.vpdpbusd.512", ints, [ints] * 3)
        dot16 = fn("llvm.x86.avx512.vpdpwssd.512", ints, [ints] * 3)
        pack8 = fn("llvm.x86.avx512.packuswb.512", bytes_, [words] * 2)
        most = fn("llvm.smax.v32i16", words, [words] * 2)
        least = fn("llvm.smin.v32i16", words, [words] * 2)
        squeeze = fn("llvm.x86.avx512.mask.compress.v16i16", few, [few, few, ir.VectorType(i1, 16)])
        pop = fn("llvm.ctpop.i16", i16, [i16])
        total64 = fn("llvm.vector.reduce.add.v8i64", i64, [ir.VectorType(i64, 8)])
        first, second, w = [
            context.make_array(t)(context, b, value=v).data for t, v in zip(signature.args, arguments)
        ]
        at = lambda base, k, kind: b.bitcast(b.gep(base, [k]), kind.as_pointer())
        load = lambda base, k, kind=words, align=2: b.load(at(base, k, kind), align=align)
        clip = lambda v: least(most(v, const(words, 0)), const(words, 255))

        def splat(v, t):
            none = ir.Constant(t, ir.Undefined)
            x = b.insert_element(none, v, i32(0))
            return b.shuffle_vector(x, none, ir.Constant(ir.VectorType(i32, t.count), [0] * t.count))

        prods, found = _alloca(b, i8, H + 64), _alloca(b, i16, H // 4 + 48)
        wide = ir.VectorType(i64, 8)
        lower, upper = ir.Constant(low, list(range(8))), ir.Constant(low, list(range(8, 16)))
        none16 = ir.Constant(ints, ir.Undefined)
        total, count = const(wide, 0), i64(0)
        ids = ir.Constant(few, list(range(16)))
        # Pass one: products, the direct sum and the list of groups that are not all zero.
        for side, src in enumerate((first, second)):
            begin = b.block
            loop, done = b.append_basic_block("tile"), b.append_basic_block("done")
            b.branch(loop)
            b.position_at_end(loop)
            i, c, names = b.phi(i64), b.phi(i64), b.phi(few)
            i.add_incoming(i64(0), begin)
            c.add_incoming(count, begin)
            names.add_incoming(ids, begin)
            s = [b.phi(ints) for _ in range(2)]
            for x in s:
                x.add_incoming(const(ints, 0), begin)
            prod, ns = [], []
            for j in range(2):
                k = b.add(i, i64(32 * j))
                p = b.mul(clip(load(src, k)), clip(load(src, b.add(k, i64(H // 2)))))
                q = b.xor(p, const(words, -32768))
                c16 = load(w, b.add(k, i64(H // 2 * side)))
                ns.append(dot16(s[j], b.bitcast(q, ints), b.bitcast(c16, ints)))
                prod.append(b.lshr(p, const(words, 9)))
            x = pack8(*prod)
            b.store(x, at(prods, b.add(i, i64(H // 2 * side)), bytes_), align=64)
            hit = b.icmp_signed("!=", b.bitcast(x, ints), const(ints, 0))
            listed = squeeze(names, const(few, 0), hit)
            b.store(listed, at(found, c, few), align=2)
            nc = b.add(c, b.zext(pop(b.bitcast(hit, i16)), i64))
            n = b.add(i, i64(64))
            nn = b.add(names, const(few, 16))
            i.add_incoming(n, loop)
            c.add_incoming(nc, loop)
            names.add_incoming(nn, loop)
            for x_, y in zip(s, ns):
                x_.add_incoming(y, loop)
            b.cbranch(b.icmp_unsigned("<", n, i64(H // 2)), loop, done)
            b.position_at_end(done)
            ids = ir.Constant(few, [H // 8 + k for k in range(16)])
            count = nc
            for v in ns:
                for part in (lower, upper):
                    total = b.add(total, b.sext(b.shuffle_vector(v, none16, part), wide))
        # Pass two: one broadcast per listed group, CHAINS groups at a time in separate sums.
        b.store(const(few, H // 4), at(found, count, few), align=2)
        b.store(const(low, 0), at(prods, i64(H), low), align=64)
        wb = b.bitcast(b.gep(w, [i64(BYTES)]), i8.as_pointer())
        pb = b.bitcast(prods, i32.as_pointer())
        kind = ints if UNITS == 16 else low
        dot = dot8 if UNITS == 16 else fn("llvm.x86.avx512.vpdpbusd.256", low, [low] * 3)
        start = [load(w, i64(OFFSET), kind)] + [const(kind, 0)] * (CHAINS - 1)
        begin = b.block
        loop, done = b.append_basic_block("group"), b.append_basic_block("groups_done")
        b.cbranch(b.icmp_signed(">", count, i64(0)), loop, done)
        b.position_at_end(loop)
        i = b.phi(i64)
        z = [b.phi(kind) for _ in range(CHAINS)]
        nz = []
        for q in range(CHAINS):
            g = b.zext(b.load(b.gep(found, [b.add(i, i64(q))]), align=2), i64)
            x = splat(b.load(b.gep(pb, [g]), align=4), kind)
            c = b.load(at(wb, b.mul(g, i64(4 * UNITS)), kind), align=4)
            nz.append(dot(z[q], x, c))
        n = b.add(i, i64(CHAINS))
        i.add_incoming(i64(0), begin)
        i.add_incoming(n, loop)
        for q in range(CHAINS):
            z[q].add_incoming(start[q], begin)
            z[q].add_incoming(nz[q], loop)
        b.cbranch(b.icmp_signed("<", n, count), loop, done)
        b.position_at_end(done)
        t = []
        for q in range(CHAINS):
            a = b.phi(kind)
            a.add_incoming(start[q], begin)
            a.add_incoming(nz[q], loop)
            t.append(a)
        while len(t) > 1:
            t = [b.add(x, y) for x, y in zip(t[::2], t[1::2])]
        a = b.ashr(b.add(t[0], const(kind, 64)), const(kind, 7))
        a = b.select(b.icmp_signed(">", a, const(kind, 0)), a, const(kind, 0))
        a = b.select(b.icmp_signed("<", a, const(kind, 255)), a, const(kind, 255))
        f = b.sext(load(w, i64(FINAL), ir.VectorType(i16, UNITS)), kind)
        y = b.mul(b.mul(a, a), f)
        for part in (lower, upper) if UNITS == 16 else (None,):
            half = y if part is None else b.shuffle_vector(y, none16, part)
            total = b.add(total, b.sext(half, wide))
        total = total64(total)
        if DEEP:
            fl, eight = ir.VectorType(f32, 16), ir.VectorType(f32, 8)
            fma = fn("llvm.fmuladd.v16f32", fl, [fl] * 3)
            fma8 = fn("llvm.fmuladd.v8f32", eight, [eight] * 3)
            own = ir.VectorType(f32, UNITS)
            fb = b.bitcast(b.gep(w, [i64(FLOATS)]), f32.as_pointer())
            one = b.fmul(b.sitofp(a, own), const(own, 1 / 255))
            feats = _alloca(b, f32, 2 * UNITS)
            b.store(one, at(feats, i64(0), own), align=4 * UNITS)
            b.store(b.fmul(one, one), at(feats, i64(UNITS), own), align=4 * UNITS)
            K = DEEP // 16
            r = [load(fb, i64(DEEP * 2 * UNITS + 16 * k), fl, 4) for k in range(K)]
            r2 = [const(fl, 0.0)] * K
            for j in range(2 * UNITS):
                x = splat(b.load(b.gep(feats, [i64(j)]), align=4), fl)
                R = r2 if j & 1 else r
                for k in range(K):
                    R[k] = fma(x, load(fb, i64(DEEP * j + 16 * k), fl, 4), R[k])
            none = ir.Constant(fl, ir.Undefined)
            t = const(eight, 0.0)
            for k in range(K):
                y = b.fadd(r[k], r2[k])
                y = b.select(b.fcmp_ordered(">", y, const(fl, 0.0)), y, const(fl, 0.0))
                y = b.select(b.fcmp_ordered("<", y, const(fl, 1.0)), y, const(fl, 1.0))
                for h, part in enumerate((lower, upper)):
                    e = load(fb, i64(DEEP * (2 * UNITS + 1) + 16 * k + 8 * h), eight, 4)
                    t = fma8(b.shuffle_vector(y, none, part), e, t)
            u = f32(0.0)
            for j in range(8):
                u = b.fadd(u, b.extract_element(t, i32(j)))
            total = b.add(total, b.fptosi(b.fmul(u, f32(ONE)), i64))
        return total

    return sig, emit


def _alloca(b, t, n):
    with b.goto_entry_block():
        slot = b.alloca(t, size=ir.Constant(ir.IntType(32), n))
        slot.align = 64
        return slot


@njit(cache=False, inline="always")
def output(us, them, row):
    if PLAIN or not AVX2:
        return reference(us, them, row)
    if WIDE:
        return row[: H + 4].view(np.int64)[H // 4] + _wide512(us, them, row)
    return row[: H + 4].view(np.int64)[H // 4] + _wide(us, them, row, LUT_FLAT)


LUT_FLAT = np.ascontiguousarray(LUT.ravel())


@njit
def reference(us, them, row):
    """Scalar version: checks, and processors without AVX2."""
    total = row[: H + 4].view(np.int64)[H // 4]
    z = np.empty(UNITS, np.int64)
    bias = row[OFFSET : OFFSET + 2 * UNITS].view(np.int32)
    table = row[BYTES:FLOATS].view(np.int8)
    for j in range(UNITS):
        z[j] = bias[j]
    for k in range(H):
        a = us if k < H // 2 else them
        m = k % (H // 2)
        p = min(255, max(0, int(a[m]))) * min(255, max(0, int(a[m + H // 2])))
        total += (p - 32768) * row[k]
        g = (k & 31) >> 3
        if WIDE:
            g = (k & 63) >> 3
            at = (k & ~63) + 8 * ((2 * g) if g < 4 else (2 * g - 7)) + (k & 7)
        else:
            if AVX2:
                g = (0, 2, 1, 3)[g]
            at = (k & ~31) + 8 * g + (k & 7)
        q = p >> 9
        if q:
            for j in range(UNITS):
                z[j] += q * table[(at >> 2) * 4 * UNITS + 4 * j + (at & 3)]
    for j in range(UNITS):
        z[j] = min(255, max(0, (z[j] + 64) >> 7))
        total += z[j] * z[j] * row[FINAL + j]
    if DEEP:
        f = row[FLOATS:STRIDE].view(np.float32)
        t = np.float32(0)
        for i in range(DEEP):
            y = f[DEEP * 2 * UNITS + i]
            for j in range(UNITS):
                x = np.float32(z[j]) * np.float32(1 / 255)
                y += x * f[DEEP * j + i] + x * x * f[DEEP * (UNITS + j) + i]
            t += min(np.float32(1), max(np.float32(0), y)) * f[DEEP * (2 * UNITS + 1) + i]
        total += np.int64(t * np.float32(ONE))
    return total
