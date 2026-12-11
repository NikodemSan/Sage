import os, sys, time, tempfile
os.environ["NUMBA_CACHE_DIR"] = tempfile.mkdtemp()
import numpy as np
from numba import njit, int64, int32, int16, float64
h = int(sys.argv[1]) if len(sys.argv) > 1 else 512
QA = 255
rng = np.random.default_rng(1)
acc32 = rng.integers(-300, 600, size=(130, 2, h + 16)).astype(np.int32)
acc16 = acc32.astype(np.int16)
w2 = rng.integers(-9000, 9000, size=8 * (2 * h + 1)).astype(np.int16)
w2f = w2.astype(np.float64)
w2_32 = w2.astype(np.int32)


@njit(inline='always', fastmath=True)
def dot_inl(us, them, wu, wt, h):
    t = 0.0
    for k in range(h):
        a = float(min(QA, max(0, us[k]))); b = float(min(QA, max(0, them[k])))
        t += a * a * wu[k] + b * b * wt[k]
    return np.int64(t)


@njit(fastmath=True)
def dot_sep(us, them, wu, wt, h):
    t = 0.0
    for k in range(h):
        a = float(min(QA, max(0, us[k]))); b = float(min(QA, max(0, them[k])))
        t += a * a * wu[k] + b * b * wt[k]
    return np.int64(t)


@njit(fastmath=True)
def dot_sep2(us, them, wu, wt, h):
    t = 0.0
    for k in range(h):
        a = min(QA, max(0, us[k])); b = min(QA, max(0, them[k]))
        t += float(a * a) * wu[k] + float(b * b) * wt[k]
    return np.int64(t)


@njit
def dot_i64(us, them, wu, wt, h):
    t = np.int64(0)
    for k in range(h):
        a = min(QA, max(0, np.int32(us[k]))); b = min(QA, max(0, np.int32(them[k])))
        t += np.int64(a * a * np.int32(wu[k])) + np.int64(b * b * np.int32(wt[k]))
    return t


@njit
def dot_i64b(us, them, wu, wt, h):
    t = np.int64(0)
    for k in range(h):
        a = min(QA, max(0, np.int32(us[k])))
        t += np.int64(a * a * np.int32(wu[k]))
    for k in range(h):
        b = min(QA, max(0, np.int32(them[k])))
        t += np.int64(b * b * np.int32(wt[k]))
    return t


def make_run(dot, wsel):
    @njit
    def run(acc, w, N):
        s = 0
        for i in range(N):
            ply = i & 127; side = i & 1; off = (i & 7) * (2 * h + 1)
            s += np.int64(w[off + 2 * h]) * QA * QA + dot(acc[ply, side], acc[ply, side ^ 1], w[off:off + h], w[off + h:off + 2 * h], h)
        return s
    return run


res = {}
for name, dot, acc, w in (("inline-fastmath f64 (current)", dot_inl, acc32, w2f), ("separate fastmath f64", dot_sep, acc32, w2f),
                          ("sep f64 int-square", dot_sep2, acc32, w2f),
                          ("int64 acc32 w16", dot_i64, acc32, w2), ("int64 acc16 w16", dot_i64, acc16, w2),
                          ("int64 2-loop acc16 w16", dot_i64b, acc16, w2), ("int64 acc32 w32", dot_i64, acc32, w2_32),
                          ("sep f64 acc16", dot_sep2, acc16, w2f)):
    run = make_run(dot, None)
    r = run(acc, w, 1000); N = 300000
    t = time.perf_counter(); r = run(acc, w, N); el = time.perf_counter() - t
    print(f"{name:32s} {el / N * 1e9:7.1f} ns  {r}")
