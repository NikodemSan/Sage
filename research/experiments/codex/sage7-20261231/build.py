"""Build the research-only runtime switches from clean Sage 6. Leave the player untouched."""
import hashlib
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BUILD = HERE / "build"
PIN = "77ac17d5874a96ec8bcd54132b223abd4c0daf7c"
NET = "13e3974f40ca377faca17aa7b86553e99ec90e3f78af5c9d7c1cf96a89c76759"
BASE = [32, 32, 32, 40, 50, 40, 150, 140, 100, 0, 0]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def activate():
    for name in list(os.environ):
        if name.startswith(("SAGE_", "NUMBA_")):
            del os.environ[name]
    os.environ["SAGE_NUMBA_CACHE"] = "0"
    sys.path[:0] = [str(BUILD), str(ROOT), str(ROOT / "testing")]


def replace(text, old, new, n=1):
    if text.count(old) != n:
        raise ValueError((old, n, text.count(old)))
    return text.replace(old, new)


def generate():
    assert sha(ROOT / "weights.npz") == NET
    BUILD.mkdir(exist_ok=True)
    s = (ROOT / "zsearch.py").read_text()
    s = replace(s, '("sinfo", np.int64, (SI_SIZE,)),',
                '("tune", np.int32, (11,)),\n        ("sinfo", np.int64, (SI_SIZE,)),')
    s = replace(s, 'sinfo = state["sinfo"][:]', 'tune = state["tune"][:]\n    sinfo = state["sinfo"][:]', 2)
    start = s.index("def corr_static(")
    end = s.index("def corr_learn(", start)
    at = s.rindex("@", start, end)
    # Cancellation is twice the smaller absolute mass of opposing signs.
    s = s[:start] + '''def corr_static(corr, corrnp, corrcont, st, side, pkey, p1, p2, raw, tune):
    a = np.int64(corr[side, pkey & (CORR_SIZE - 1)]) * tune[0]
    b = np.int64(corrnp[0, side, piece_key(st, 0)]) * tune[1]
    c = np.int64(corrnp[1, side, piece_key(st, 1)]) * tune[1]
    d = np.int64(0)
    if p1 >= 0 and p2 >= 0:
        d = np.int64(corrcont[p2, p1]) * tune[2]
    v = a + b + c + d
    disagreement = (abs(a) + abs(b) + abs(c) + abs(d) - abs(v)) // CORR_LIM
    value = raw + v // CORR_LIM
    return min(MATE_BOUND - 1, max(-MATE_BOUND + 1, value)), disagreement


''' + s[at:]
    s = replace(s, "p1, p2, diff, depth):", "p1, p2, diff, depth, tune):")
    s = replace(s, "diff * depth * CORR_RATE", "diff * depth * tune[3]")
    s = replace(s, "best - ss[row, SS_EVAL],\n                    depth,", "best - ss[row, SS_EVAL],\n                    depth, tune,")
    s = replace(s, "stand = corr_static(", "stand, _ = corr_static(")
    s = replace(s, "static_eval = corr_static(", "static_eval, disagreement = corr_static(")
    for row in ("row", "qrow"):
        a = f"ss[{row} - 2, SS_PT] if ply >= 2 else -1,\n            raw,"
        s = replace(s, a, a + " tune,")


    s = replace(s, "    if incheck:\n        raw = EVAL_NONE\n        static_eval = -INF", "    disagreement = 0\n    if incheck:\n        raw = EVAL_NONE\n        static_eval = -INF")
    s = replace(s, "RFP_MARGIN * depth", "RFP_MARGIN * depth + min(64, disagreement * tune[9])")
    s = replace(s, "LMR = np.zeros((64, 64), dtype=np.int32)", "LMR = np.zeros((64, 64), dtype=np.int32)\nLMR_Q = np.zeros_like(LMR)")
    q = "LMR_BASE + math.log(_d) * math.log(_m) / LMR_DIV"
    s = replace(s, f"int({q})", f"int({q})\n        LMR_Q[_d, _m] = round(256 * ({q}))")
    s = replace(s, "                red -= hscore // LMR_HIST_DIV", """                if tune[10]:
                    base = LMR_Q[min(depth, 63), min(legal, 63)]
                    red = (base - hscore * 256 // LMR_HIST_DIV + 128) // 256
                else:
                    red -= hscore // LMR_HIST_DIV""")
    e = (ROOT / "zengine.py").read_text()
    e = replace(e, 'self.sinfo = self._storage["sinfo"]',
                'self.tune = self._storage["tune"]\n        self.tune[:] = ' + repr(BASE) + '\n        self.sinfo = self._storage["sinfo"]')
    e = replace(e, "0.5 if stable < 3 else 0.4", "int(self.tune[4 if stable < 3 else 5]) / 100")
    e = replace(e, "(TM_NODE_BASE - frac) * TM_NODE_MULT", "(int(self.tune[6]) / 100 - frac) * (int(self.tune[7]) / 100)")
    e = replace(e, "max(0, fall - 10) / 100.0", "max(0, fall - 10) / int(self.tune[8])")
    for name, body in (("zengine.py", e), ("zsearch.py", s), ("params.json", (ROOT / "params.json").read_text())):
        (BUILD / name).write_text(body, encoding="utf8", newline="\n")


def verify():
    activate()
    import agent
    import check_sage6 as test
    import zsearch as zs
    assert Path(zs.__file__).parent == BUILD and test.settings_match()
    assert agent.TB is not None and agent.WEIGHTS == NET
    assert zs.CORR_MODE == 1 and zs.CORR_MINOR_W == 0
    rows = json.loads(json.dumps(list(test.traces(agent))))
    expected = json.loads(test.TRACES.read_bytes())["fixtures"]
    assert len(expected) == len(rows) == 24
    for a, b in zip(rows, expected):
        if a != b:
            raise RuntimeError((a["i"], a["result"], b["result"], a["nodes"], b["nodes"]))
    print("Matched 24 Sage 6 histories", sum(r["nodes"] for r in rows), "nodes")
    (BUILD / "verified.json").write_text(json.dumps(fingerprints()))


def fingerprints():
    return {p.name: sha(p) for p in [BUILD / "zsearch.py", BUILD / "zengine.py", BUILD / "params.json", ROOT / "weights.npz"]}


if __name__ == "__main__":
    generate()
    verify()
