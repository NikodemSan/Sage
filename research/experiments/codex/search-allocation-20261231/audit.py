"""Validate saved probes and generated code without starting an engine."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

import build
import fit
import match
from build import HERE, ROOT, sha


def manifests():
    assert sha(ROOT / "weights.npz") == build.NET
    for mod, folder in [(build, "data"), (match, "games")]:
        manifest = json.loads((HERE / folder / "manifest.json").read_bytes())
        assert manifest["pin"] == build.PIN and manifest["net"] == build.NET
        old = mod.BUILD
        with TemporaryDirectory() as tmp:
            mod.BUILD = Path(tmp)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    mod.generate()
                for name, expected in manifest["hashes"].items():
                    path = mod.BUILD / name
                    if name == "zengine.py":
                        path = ROOT / name
                    elif name not in ("zsearch.py", "params.json"):
                        path = HERE / name
                    if name == "params.json":
                        # Runtime manifest was captured with Git for Windows autocrlf.
                        raw = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
                        assert hashlib.sha256(raw).hexdigest() == expected
                    else:
                        assert sha(path) == expected, name
            finally:
                mod.BUILD = old


def estimate(y, select, group):
    sums = np.bincount(group, weights=select*y)
    counts = np.bincount(group, weights=select)
    mean = sums.sum() / counts.sum()
    return mean, (sums - counts*mean) / counts.sum()


def compare(y, chosen, stock, group):
    a, u = estimate(y, chosen, group)
    b, v = estimate(y, stock, group)
    k = len(u)
    se = np.sqrt(k/(k-1) * ((u-v)**2).sum())
    return dict(learned=a, stock=b, difference=a-b, paired_se=se,
                interval=[a-b-1.96*se, a-b+1.96*se])


def main():
    manifests()
    sizes = []
    for j in range(32, 40):
        with np.load(fit.DATA / f"b{j:02d}.npz", allow_pickle=False) as z:
            sizes.extend(z["headers"][:, 5].astype(int))
    assert len(sizes) == 240
    group = np.repeat(np.arange(240), sizes)
    x, a, m, n = fit.read(32, 40)
    tree = json.loads(match.TREE.read_bytes())
    policy = np.zeros_like(a)
    for leaf, idx in fit.leaves(tree, x, np.arange(len(a))):
        policy[idx] = leaf["action"]
    # Same fixed hash as match.generate, no code from an unpinned model.
    code = "lambda depth, red, legal, hscore, alpha, corr_abs: " + match.emit(tree)
    given = dict(static_eval=0)
    func = eval(code.replace("new_depth", "(depth-1)"), {"__builtins__": {}, **given})
    rows = x[:, [0, 1, 3, 4, 5, 6]].tolist()
    assert np.array_equal(policy, np.fromiter((func(*row) for row in rows), dtype=int))
    policy[(policy == 1) & (x[:, 2] == 1)] = 0
    result = dict(positions=len(sizes), checked_rows=len(a))
    for name, y in [("miss", m), ("nodes", n), ("penalty", fit.utility(m, n))]:
        result[name] = compare(y, a == policy, a == 0, group)
    raw = json.dumps(result, indent=2) + "\n"
    print(raw)
    (HERE / "diagnostic.json").write_text(raw, newline="\n")


if __name__ == "__main__":
    main()
