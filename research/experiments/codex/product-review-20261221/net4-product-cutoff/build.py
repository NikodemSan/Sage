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
INPUTS = ("PLAN.md","prepare.py","build.py","sanity.py","policy.py","screen.py","analyse.py")
CPUS = (0, 2, 4, 6, 8, 10)
NODES = 163840
JUDGE = 800000
VERIFY_IDS = tuple(range(12))
DIAGNOSTICS = ("q_candidates","q_change","q_cp","r_candidates","r_change","r_cp")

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


def patch(engine,search,probe):
    en=engine
    z=one(search,'MATE = 30000', "@njit(cache=False, inline='always')\n"+(R/'policy.py').read_text(encoding='utf8')+"\nMATE = 30000")
    if probe:
        en=one(en,"        self.sinfo[:] = 0","        self.sinfo[:] = 0\n        self.sinfo[12] = self.node_cap\n        self.sinfo[13] = self.arm_code")
        z=one(z,'SI_SIZE = 12',f'SI_SIZE = {14+len(DIAGNOSTICS)}')
        z=one(z,'    sinfo[SI_CHECK] += 1', """    if sinfo[12] and sinfo[SI_NODES] >= sinfo[12]:
        sinfo[SI_STOP] = 1
        return
    sinfo[SI_CHECK] += 1""")
    for marker,var,pos in (('        if stand >= beta:', 'stand',14),
           ('        if depth <= RFP_DEPTH and static_eval - (RFP_MARGIN * depth - (RFP_IMPROVING if improving else 0)) >= beta and static_eval < MATE_BOUND:', 'static_eval',17)):
        expr=f"cutoff_value({var}, beta, tt_hit and tt_score == {var}, MATE_BOUND)"
        extra=f"            {var} = {expr}"
        if probe:
            extra=f"""            if sinfo[13] != 0:
                reduced_bound = {expr}
                sinfo[{pos}] += 1
                if reduced_bound != {var}:
                    sinfo[{pos+1}] += 1
                    sinfo[{pos+2}] += {var} - reduced_bound
                if sinfo[13] == 1:
                    {var} = reduced_bound"""
        z=one(z,marker,marker+"\n"+extra)
    return en,z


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
            if name == "zengine.py" and arm == "probe":
                output(path, en)
            elif name == "zsearch.py":
                output(path, z)
            else:
                shutil.copyfile(BASE / name, path)
        assert sorted(f for f, h in pin.items() if sha(dest / f) != h) == (["zengine.py", "zsearch.py"] if arm=="probe" else ["zsearch.py"])
    save(R / "lock.json", lock())
    print("Frozen", sha(R / "lock.json"))


if __name__ == "__main__":
    build()
