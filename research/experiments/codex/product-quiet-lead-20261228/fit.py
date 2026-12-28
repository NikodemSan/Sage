import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
"""One deterministic, single-core L-BFGS fit on stable alternatives in A only."""
from menus import (Q, R, store, source, sha, np, numba, features, roots,
                   menu, env, SIZE, WIDTHS)
import math

RIDGE = 4.0
SCALE = 2048


def load():
    xx, yy, nn = [], [], []
    eligible = actions = 0
    for slot, x in roots('A'):
        x = x[np.abs(x[:,22]) <= 49152]
        f = features(x)
        first, size, valid, yes, no = menu(x)
        eligible += int(valid.sum())
        actions += int(size[valid].sum())
        resolved = yes | no
        if not len(x):
            continue
        mixed = valid & np.logical_or.reduceat(yes,first) & np.logical_or.reduceat(no,first)
        use = np.repeat(mixed,size) & resolved
        xx.append(f[use])
        yy.append(yes[use])
        nn.append(np.add.reduceat(resolved.astype(np.int64),first)[mixed])
    assert 0 < eligible <= 43635 and 0 < actions <= 1116547
    x, y, lengths = np.concatenate(xx), np.concatenate(yy), np.concatenate(nn)
    starts = np.r_[0,lengths.cumsum()]
    assert starts[-1] == len(x) and lengths.min() >= 2
    counts = np.add.reduceat(y.astype(np.int64),starts[:-1])
    assert ((counts>0) & (counts<lengths)).all()
    target = y / np.repeat(counts,lengths)
    total = np.repeat(1/lengths,lengths)
    diag = np.full(SIZE,RIDGE)
    for j in range(len(WIDTHS)):
        diag += np.bincount(x[:,j],weights=total,minlength=SIZE)
    return x, target, starts, 1/np.sqrt(diag)


@numba.njit(cache=True)
def lossgrad(w, x, target, starts):
    g = w*RIDGE
    obj = RIDGE*0.5*(w*w).sum()
    z = np.empty(len(x))
    for group in range(len(starts)-1):
        a,b = starts[group],starts[group+1]
        maximum = -1e100
        for i in range(a,b):
            v = 0.0
            for j in range(x.shape[1]):
                v += w[x[i,j]]
            maximum = max(v,maximum)
            obj -= v*target[i]
            z[i] = v
        den = 0.0
        for i in range(a,b):
            z[i] = math.exp(z[i]-maximum)
            den += z[i]
        obj += maximum + math.log(den)
        for i in range(a,b):
            diff = z[i]/den - target[i]
            for j in range(x.shape[1]):
                g[x[i,j]] += diff
    return obj, g


def solve(fun):
    w = np.zeros(SIZE)
    v, g = fun(w)
    log, hist = [], []
    for it in range(81):
        gn = float(np.linalg.norm(g))
        log.append(dict(step=it,loss=v,norm=gn))
        if gn < 1e-4 or it == 80:
            break
        d = -g
        alphas = []
        for s,y,rho in reversed(hist):
            a = rho*(s@d)
            alphas.append(a)
            d -= y*a
        if hist:
            s,y,rho = hist[-1]
            d /= rho*(y@y)
        for (s,y,rho),a in zip(hist,reversed(alphas),strict=True):
            d += s*(a-rho*(y@d))
        slope = d@g
        assert slope < 0
        step = 1.
        while True:
            wt = w+step*d
            vt, gt = fun(wt)
            if vt <= v+1e-4*slope*step:
                break
            step *= .5
            assert step > 2**-32
        s, y = wt-w, gt-g
        if s@y > 1e-15:
            hist.append((s,y,1./(s@y)))
            hist = hist[-12:]
        w, v, g = wt, vt, gt
    return w, log


def main():
    assert __debug__
    x, target, starts, pre = load()
    def fun(theta):
        v,g = lossgrad(pre*theta,x,target,starts)
        return v,g*pre
    rng = np.random.default_rng(23122601)
    test = rng.standard_normal(SIZE)
    direction = rng.standard_normal(SIZE)/np.sqrt(SIZE)
    delta = direction*1e-3
    fd = (fun(test+delta)[0] - fun(test-delta)[0])/2e-3
    analytical = fun(test)[1]@direction
    assert abs(fd-analytical) < 2e-5
    sol, log = solve(fun)
    w = sol*pre
    quant = np.rint(w*SCALE)
    assert abs(quant).max() < 32768
    values = quant.astype(np.int16)
    export_loss = lossgrad(values.astype(float)/SCALE,x,target,starts)[0]
    assert export_loss < log[0]['loss'] and export_loss < log[-1]['loss'] + .1
    record = dict(code=source('PLAN.md menus.py quiet.py fit.py'),input=sha(Q/'all.json'),
                  environment=env(),menus=len(starts)-1,actions=len(x),passes=int((target>0).sum()),
                  ridge=RIDGE,scale=SCALE,coefficients=values.tolist(),
                  table_sha256=__import__('hashlib').sha256(values.tobytes()).hexdigest(),
                  gradient_check=[fd,analytical],log=log,export_loss=export_loss)
    store(R/'coefficients.json',record)
    print(record['menus'],record['actions'],log[0],log[-1],export_loss,
          values.min(),values.max(),record['table_sha256'])


if __name__=='__main__':
    main()
