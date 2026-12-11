import os, sys, time, tempfile
os.environ["NUMBA_CACHE_DIR"] = tempfile.mkdtemp()
import numpy as np
from numba import njit
h = int(sys.argv[1]) if len(sys.argv) > 1 else 512
rng = np.random.default_rng(1)
acc32 = rng.integers(-3000, 3000, size=(130, 2, h + 16)).astype(np.int32)
acc16 = rng.integers(-3000, 3000, size=(130, 2, h)).astype(np.int16)
w1 = rng.integers(-500, 500, size=(6145, h)).astype(np.int16)


@njit
def upd(acc, node, side, h, w1, i0, i1):
    dst = acc[node, side]; src = acc[node - 1, side]; ra = w1[i0]; rs = w1[i1]
    for k in range(h): dst[k] = src[k] + ra[k] - rs[k]


@njit
def upd3(acc, node, side, h, w1, i0, i1, i2):
    dst = acc[node, side]; src = acc[node - 1, side]; ra = w1[i0]; rs = w1[i1]; rs1 = w1[i2]
    for k in range(h): dst[k] = src[k] + ra[k] - rs[k] - rs1[k]


@njit
def run(acc, w1, N):
    for i in range(N):
        upd(acc, 1 + (i & 63), i & 1, h, w1, (i * 7919) % 6144, (i * 104729) % 6144)


@njit
def run3(acc, w1, N):
    for i in range(N):
        upd3(acc, 1 + (i & 63), i & 1, h, w1, (i * 7919) % 6144, (i * 104729) % 6144, (i * 31) % 6144)


for name, f, a in (("int32 acc add/sub", run, acc32), ("int16 acc add/sub", run, acc16), ("int32 acc cap", run3, acc32), ("int16 acc cap", run3, acc16)):
    f(a, w1, 10); N = 1000000
    t = time.perf_counter(); f(a, w1, N); el = time.perf_counter() - t
    print(f"{name:20s} {el / N * 1e9:6.1f} ns")
