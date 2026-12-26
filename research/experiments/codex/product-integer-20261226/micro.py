"""Arithmetic and cost of the paired output alone, with pre-existing weights."""
from resource_lane import pin
lane = pin(10, False)
from pathlib import Path
import sys
import hashlib
import json
import time
import numpy as np
import numba
import llvmlite
from numba import njit
import zpaired

R = Path(__file__).resolve().parent
D = R.parent
TARGETS = {
    1024: (D/'sage-main-product/weights.npz', 'b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'),
    2048: (D/'net4-product2048/fast/run-4/epoch-4.npz', '0bd1ff918b24f04a14f76285b950b9e5e25bbf563dadf87c4142d7b997795166')
}
SEED = 26122523


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


@njit(fastmath=True, inline='never')
def original(us, them, wu, wt, h):
    total = 0.
    for k in range(h // 2):
        a = min(255, max(0, us[k]))
        b = min(255, max(0, them[k]))
        c = min(255, max(0, us[k+h//2]))
        d = min(255, max(0, them[k+h//2]))
        total += float(a*c) * wu[k] + float(b*d) * wt[k]
    return np.int64(total)


@njit
def run_base(x, weights, result, repeats):
    n, sides, h = x.shape
    total = np.int64(0)
    for r in range(repeats):
        for i in range(n):
            k = (i+r)&7
            j = (i+r)%n
            w = weights[k]
            v = 65025 * np.int64(w[h]) + original(x[j,0], x[j,1], w[:h//2], w[h//2:h], h)
            result[i] = v
            total += v
    return total


@njit
def run_trial(x, weights, result, repeats):
    n, sides, h = x.shape
    total = np.int64(0)
    for r in range(repeats):
        for i in range(n):
            k = (i+r)&7
            j = (i+r)%n
            v = zpaired.paired(x[j,0], x[j,1], weights[k], h)
            result[i] = v
            total += v
    return total


@njit
def run_scalar(x, weights, result, repeats):
    n, sides, h = x.shape
    total = np.int64(0)
    for r in range(repeats):
        for i in range(n):
            k = (i+r)&7
            j = (i+r)%n
            v = zpaired.scalar(x[j,0], x[j,1], weights[k], h)
            result[i] = v
            total += v
    return total


def check(h, net, packed, rng):
    # Cover every clipped pair from both sides, then every head on every case.
    a = np.arange(256, dtype=np.int16)
    lo, hi = np.meshgrid(a, a)
    n = 65536 // (h//2)
    grid = np.concatenate([lo.reshape(n,-1), hi.reshape(n,-1)], 1)
    grid = np.stack([grid, np.roll(grid,1,axis=0)], axis=1)
    stress = np.array([-32768, -1, 0, 1, 127, 128, 129, 254, 255, 256, 32767], np.int16)
    signs = np.repeat(net[:,:h].reshape(8,2,-1)>0, 2, axis=0)
    signs[::2] = ~signs[::2]
    extremes = 255 * np.concatenate([signs, signs], axis=2).astype(np.int16)
    tests = np.concatenate([grid, extremes, np.broadcast_to(stress[:,None,None], (len(stress),2,h)),
                     rng.choice(stress, size=(257,2,h)), rng.integers(-32768,32768,(128,2,h),dtype=np.int16),
                     rng.integers(-800,801,(640,2,h),dtype=np.int16)])
    assert tests.dtype == np.int16
    targets = []
    for i in range(0, len(tests), 32):
        c = np.clip(tests[i:i+32], 0, 255).astype(np.int64)
        products = (c[:,:,:h//2] * c[:,:,h//2:]).reshape(len(c),h)
        # Every item in this block gets all eight weights. Indexing in each
        # vectorized test is independent of the engine's own conversion code.
        expected = products @ net[:,:h].T + net[:,h] * 65025
        expected = expected.ravel()
        targets.append(expected)
        x = np.repeat(tests[i:i+32],8,axis=0)
        for fn, items, w in ((run_base,x.astype(np.int32),net.astype(np.float64)),
                             (run_scalar,x,packed), (run_trial,x,packed)):
            got = np.empty(len(x), np.int64)
            assert fn(items,w,got,1) == expected.sum()
            np.testing.assert_array_equal(expected, got)
    all_values = np.concatenate(targets)
    return dict(cases=len(all_values), minimum=int(all_values.min()), maximum=int(all_values.max()),
                digest=hashlib.sha256(all_values.tobytes()).hexdigest())


def measure(h):
    p, expected = TARGETS[h]
    assert sha(p) == expected
    z = np.load(p, allow_pickle=False)
    raw = z['w2']
    w1 = z['w1']
    net = raw.reshape(8,-1).astype(np.int64)
    packed = zpaired.pack(w1, raw).reshape(8,h+4)
    rng = np.random.default_rng(SEED+h)
    checked = check(h,net,packed,rng)
    # Confirm refusal of unsupported input and partial sums.
    for bad, other in [(np.full_like(w1, 2000),raw), (w1,np.full_like(raw,-32768)), (w1,raw[:-1])]:
        try:
            zpaired.pack(bad,other)
        except ValueError:
            continue
        raise AssertionError('unsafe input accepted')
    bad_row = packed[0,:h]
    try:
        zpaired.paired(bad_row,bad_row,bad_row,h)
    except ValueError:
        pass
    else:
        raise AssertionError('short row accepted')
    # Same data, checksums and changing item sequence, kept small enough for L2.
    n, reps = 24, 8192
    x = rng.integers(-400,401,(n,2,h),dtype=np.int16)
    baseline, trial = (x.astype(np.int32),net.astype(np.float64)),(x,packed)
    y = np.empty(n,np.int64)
    pre = run_base(*baseline,y,reps)
    assert pre == run_trial(*trial,y,reps)
    raw_times = []
    pair = [('base',run_base,baseline),('trial',run_trial,trial)]
    for i in range(16):
        times = {}
        for label, fn, args in (pair if i%2==0 else pair[::-1]):
            t0 = time.perf_counter_ns()
            s = fn(*args,y,reps)
            times[label] = (time.perf_counter_ns()-t0)/(n*reps)
            assert s == pre
        raw_times.append(times)
    med = {label:float(np.median([t[label] for t in raw_times])) for label in ('base','trial')}
    lane_bound = np.abs(net[:,:h]).reshape(8,2,-1,2,8,2).sum(axis=(2,5)).max()
    print(h, checked['cases'], med, 'cost ratio', med['trial']/med['base'], flush=True)
    return dict(model=expected,h=h,median_ns=med,ratio=med['trial']/med['base'],raw_ns=raw_times,
            order='base first on even indices',calls=n*reps,oracle=checked,checksum=int(pre),
            input_bound=34*int(np.abs(w1[:-1]).max())+int(np.abs(w1[-1]).max()),
            weighted_lane_bound=int(lane_bound)*32768)


if __name__ == '__main__':
    assert __debug__
    log = R/('micro-%d.json'%sys.version_info.minor)
    assert not log.exists()
    report = dict(environment=[sys.version.split()[0],np.__version__,numba.__version__,llvmlite.__version__],
        cpu=lane,seed=SEED,avx2=zpaired.AVX2,code={n:sha(R/n) for n in ('micro.py','resource_lane.py','zpaired.py')},
        tests=[measure(h) for h in TARGETS])
    asm = run_trial.inspect_asm(run_trial.signatures[0])
    report['madd_instructions'] = asm.count('vpmaddwd')
    assert not zpaired.AVX2 or report['madd_instructions'] >= 4
    with log.open('x',encoding='utf8',newline='\n') as f:
        f.write(json.dumps(report,indent=2)+'\n')
