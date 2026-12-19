"""Generate disposable release and instrumented arms. No changes to existing inputs."""
from pathlib import Path
import ast
import hashlib
import json
import shutil

R = Path(__file__).resolve().parent
D = R.parent
BASE = D / "net4-product1024-export/engine"
PINS = D / "net4-product1024-match/pins.json"
CASES = D / "net4-width512-phase/Stage1/sample.json"
PRIOR = D / "net4-width512-common/screen.json"
SF = D / "net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe"
PIN = "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38"
NET = "b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2"
HELD = {
    PINS: "d5a1a62b6a81b4d1751e4a8c9bcd6b41d5c9ee5e8d522642cf45e9b30365ac16",
    CASES: "51254dc2dbe9269616c6300ec576e4c0f423c29a31267cf63252a334065d4a42",
    PRIOR: "cbdd69aad9731a2930c0e182409fa1e61e1a667a0e30e2a6cb8f173d7416bede",
    SF: "c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911",
}
INPUTS = ("PLAN.md", "BRIDGE.md", "signal_update.py", "build.py", "sanity.py",
          "screen.py", "analyse.py", "bridge.py")
CPUS = (0, 2, 4, 6, 8, 10)
NODES = 163840
JUDGE = 800000
VERIFY_IDS = tuple(range(12))
DIAGNOSTICS = (
    "samples", "changed_entry", "menus", "menu_first_changes",
    "ordinary_reductions", "more_depth", "less_depth",
    "history_tests", "more_pruning", "less_pruning", "quiet_scores", "nonzero_prior",
)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    with path.open("x", encoding="utf8", newline="\n") as f:
        json.dump(value, f, indent=1, sort_keys=True, allow_nan=False)
        f.write("\n")


def output(path, source):
    ast.parse(source, filename=str(path))
    with path.open("x", encoding="utf8", newline="\n") as f:
        f.write(source)


def one(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Expected exactly one site: {old}")
    return source.replace(old, new)


def patch(engine, search, probe):
    en = one(engine, "self.history = np.zeros((2, 120 * 120)",
             "self.history = np.zeros((4, 120 * 120)")
    en = one(en, "self.ss = np.zeros((zs.SS_ROWS, 4)",
             "self.ss = np.zeros((zs.SS_ROWS, 5)")
    en = one(en, "        self.ss[:] = 0",
             "        self.ss[:] = 0\n        self.history[2:, :] = 0")
    z = one(search, "HIST_MAX = 16384", """HIST_MAX = 16384
# Two further rows hold priors by mover and from-to index. Columns 0-1
# are never legal move keys and carry the mean and effective sample count.
SS_QUIET_STATIC = 4


@njit(cache=False, inline='always')
""" + (R / "signal_update.py").read_text(encoding="utf8").split("\n", 1)[1])
    # Record that static evaluation really took place. Cleared before a child.
    # Never re-use a stale child after an instant TT, draw or qsearch return.
    z = one(z, "        ss[row, SS_EVAL] = static_eval\n        if tt_hit:",
            "        ss[row, SS_EVAL] = static_eval\n"
            "        ss[row, SS_QUIET_STATIC] = static_eval\n        if tt_hit:")
    order = "            s = history[side, fr * 120 + to]"
    before = "            hscore = history[side, fr * 120 + to]"
    add = "history[side + 2, fr * 120 + to]"
    for marker, name in ((order, "s"), (before, "hscore")):
        action = name + " += " + add
        if probe:
            action = "if history.shape[0] == 4:\n                " + action
        z = one(z, marker, marker + "\n            " + action)
    z = one(z, "        score = 0\n        while True:", """        score = 0
        first_stage = stage
        observe = (is_quiet and not incheck and not gives_check and excluded == 0
                   and abs(ss[row, SS_EVAL]) <= 600)
        if observe:
            ss[row + 1, SS_QUIET_STATIC] = EVAL_NONE
        while True:""")
    marker = "            if sinfo[SI_STOP] or score <= alpha:"
    z = one(z, marker, """            if observe and stage == first_stage and not sinfo[SI_STOP]:
                child_static = ss[row + 1, SS_QUIET_STATIC]
                if abs(child_static) <= 600:
                    slot = side + 2
                    code = fr * 120 + to
                    mean, count, previous = update_signal(
                        history[slot, 0], history[slot, 1], history[slot, code],
                        ss[row, SS_EVAL], child_static)
                    history[slot, 0] = mean
                    history[slot, 1] = count
                    history[slot, code] = previous
""" + marker)
    if probe:
        en, z = diagnostics(en, z)
    ast.parse(en)
    ast.parse(z)
    return en, z


def diagnostics(en, z):
    # Shape 2 is unmodified, 5 is passive, 4 applies priors.
    en = one(en, "        self.sinfo[:] = 0",
             "        self.sinfo[:] = 0\n        self.sinfo[12] = self.node_cap")
    z = one(z, "SI_SIZE = 12", f"SI_SIZE = {13 + len(DIAGNOSTICS)}")
    z = one(z, "    sinfo[SI_CHECK] += 1", """    if sinfo[12] and sinfo[SI_NODES] >= sinfo[12]:
        sinfo[SI_STOP] = 1
        return
    sinfo[SI_CHECK] += 1""")
    z = one(z, "        observe = (is_quiet", "        observe = (history.shape[0] >= 4 and is_quiet")
    z = one(z, "                    history[slot, 0] = mean", """                    sinfo[13] += 1
                    if previous != history[slot, code]:
                        sinfo[14] += 1
                    history[slot, 0] = mean""")
    # Only passive instrumentation inspects menus before picking/pruning.
    z = one(z, "    best = -INF\n    best_move = 0\n    alpha_orig = alpha", """    if history.shape[0] == 5 and not incheck and excluded == 0:
        ranked = 0
        top_old = -SC_TT
        top_new = -SC_TT
        i_old = -1
        i_new = -1
        for j in range(n):
            pmv = mv[j]
            if sc[j] >= SC_COUNTER or pmv & (F_CAPTURE | M_PROMO):
                continue
            ranked += 1
            pcode = (pmv & M_FROM) * 120 + ((pmv & M_TO) >> 7)
            alt = sc[j] + history[side + 2, pcode]
            if sc[j] > top_old:
                top_old = sc[j]
                i_old = j
            if alt > top_new:
                top_new = alt
                i_new = j
        if ranked >= 2:
            sinfo[15] += 1
            if i_old != i_new:
                sinfo[16] += 1

    best = -INF
    best_move = 0
    alpha_orig = alpha""")
    z = one(z, "                if lmr_d <= 4 and hscore < -HIST_PRUNE * depth:", """                if history.shape[0] == 5 and lmr_d <= 4:
                    sinfo[20] += 1
                    would_skip = hscore + history[side + 2, fr * 120 + to] < -HIST_PRUNE * depth
                    did_skip = hscore < -HIST_PRUNE * depth
                    if would_skip and not did_skip:
                        sinfo[21] += 1
                    if did_skip and not would_skip:
                        sinfo[22] += 1
                if lmr_d <= 4 and hscore < -HIST_PRUNE * depth:""")
    z = one(z, "            if red < 0:\n                red = 0", """            if history.shape[0] == 5 and is_quiet:
                sinfo[17] += 1
                alt_history = hscore + history[side + 2, fr * 120 + to]
                alt_red = red + hscore // LMR_HIST_DIV - alt_history // LMR_HIST_DIV
                cap_red = max(0, new_depth - 1)
                alt_red = min(cap_red, max(0, alt_red))
                actual_red = min(cap_red, max(0, red))
                if alt_red < actual_red:
                    sinfo[18] += 1
                if alt_red > actual_red:
                    sinfo[19] += 1
            if red < 0:
                red = 0""")
    z = one(z, "            hscore = history[side, fr * 120 + to]", """            if history.shape[0] == 5:
                sinfo[23] += 1
                if history[side + 2, fr * 120 + to] != 0:
                    sinfo[24] += 1
            hscore = history[side, fr * 120 + to]""")
    return en, z


def source():
    for path, expected in HELD.items():
        assert sha(path) == expected, path
    pin = read(PINS)["trial"]
    assert len(pin) == 7 and pin["weights.npz"] == NET
    for name, expected in pin.items():
        assert sha(BASE / name) == expected, name
    assert not (BASE / "params.json").exists()
    return pin


def lock():
    pin = source()
    files = {f: sha(R / f) for f in INPUTS}
    for arm in ("trial", "probe"):
        assert not (R / arm / "params.json").exists()
        for name in pin:
            files[arm + "/" + name] = sha(R / arm / name)
    return dict(source=PIN + " + T13 + Product 1024", control=pin, files=files,
                inputs={p.relative_to(D).as_posix(): h for p, h in HELD.items()},
                cpus=list(CPUS), nodes=NODES, teacher_cap=JUDGE, verify_ids=list(VERIFY_IDS))


def build():
    assert __debug__, "do not use python -O"
    pin = source()
    for p in (R / "trial", R / "probe", R / "lock.json"):
        assert not p.exists(), p
    for name in INPUTS:
        assert (R / name).is_file()
    engine = (BASE / "zengine.py").read_text(encoding="utf8")
    search = (BASE / "zsearch.py").read_text(encoding="utf8")
    for arm in ("trial", "probe"):
        en, z = patch(engine, search, arm == "probe")
        dest = R / arm
        dest.mkdir()
        for name in pin:
            path = dest / name
            if name == "zengine.py":
                output(path, en)
            elif name == "zsearch.py":
                output(path, z)
            else:
                shutil.copyfile(BASE / name, path)
        assert sorted(f for f, h in pin.items() if sha(dest / f) != h) == ["zengine.py", "zsearch.py"]
    save(R / "lock.json", lock())
    print("Frozen", sha(R / "lock.json"))


if __name__ == "__main__":
    build()
