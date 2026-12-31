"""Generate a fixed, standalone candidate and compare it with the instrumented search."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile
from build import HERE, ROOT, BUILD, PIN, activate, replace, sha
from joint import ACTIVE, check_fit

TARGET = BUILD / "fixed"
LABEL = "sage6-ryzen-joint-20261231"


def materialize():
    check_fit()
    TARGET.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((ROOT / "provenance.json").read_bytes())
    for name, digest in manifest["file_sha256"].items():
        data = (ROOT / name).read_bytes()
        if name.endswith((".py", ".json")):
            data = data.replace(b"\r\n", b"\n")
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(name)
        out = TARGET / name
        out.parent.mkdir(exist_ok=True)
        out.write_bytes(data)
    s = (BUILD / "zsearch.py").read_text()
    e = (BUILD / "zengine.py").read_text()
    s = replace(s, '        ("tune", np.int32, (11,)),\n', '')
    s = replace(s, '    tune = state["tune"][:]\n', '', 2)
    s = replace(s, ', tune)', ')', 2)
    s = replace(s, ', tune,', ',', 3)
    s = replace(s, '''                if tune[10]:
                    base = LMR_Q[min(depth, 63), min(legal, 63)]
                    red = (base - hscore * 256 // LMR_HIST_DIV + 128) // 256
                else:
                    red -= hscore // LMR_HIST_DIV''', '''                base = LMR_Q[min(depth, 63), min(legal, 63)]
                red = (base - hscore * 256 // LMR_HIST_DIV + 128) // 256''')
    params = json.loads((TARGET / "params.json").read_bytes())
    for i, key in enumerate(("CORR_PAWN_W", "CORR_NP_W", "CORR_CONT_W", "CORR_RATE")):
        params[key] = ACTIVE[i]
        s = s.replace(f"tune[{i}]", key)
    assert ACTIVE[9:] == [2, 1]
    s = replace(s, "disagreement * tune[9]", "disagreement * 2")
    e = e[:e.index('        self.tune =')] + e[e.index('        self.sinfo ='):]
    e = replace(e, "int(self.tune[4 if stable < 3 else 5]) / 100", f"{ACTIVE[4]/100} if stable < 3 else {ACTIVE[5]/100}")
    e = replace(e, "(int(self.tune[6]) / 100 - frac) * (int(self.tune[7]) / 100)", "(TM_NODE_BASE - frac) * TM_NODE_MULT")
    e = replace(e, "TM_NODE_BASE = 1.5", f"TM_NODE_BASE = {ACTIVE[6]/100}")
    e = replace(e, "TM_NODE_MULT = 1.4", f"TM_NODE_MULT = {ACTIVE[7]/100}")
    e = replace(e, "int(self.tune[8])", str(ACTIVE[8]))
    assert 'tune[' not in s + e
    agent = replace((TARGET / "agent.py").read_text(), manifest["runtime"]["build_label"], LABEL)
    for name, body in [("zengine.py", e), ("zsearch.py", s), ("agent.py", agent),
                       ("params.json", json.dumps(params, indent=1) + "\n")]:
        (TARGET / name).write_text(body, encoding="utf8", newline="\n")
    manifest.pop("comparison")
    manifest.pop("superseded_metadata_sha256")
    manifest.update(previous_player=PIN, source="Sage 6 with frozen Ryzen correction, time use, RFP and LMR changes",
                    variant=LABEL, status="Local research candidate. Competition-clock strength untested.")
    manifest["runtime"]["build_label"] = LABEL
    manifest["file_sha256"] = {name: sha(TARGET / name) for name in manifest["file_sha256"]}
    (TARGET / "provenance.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", newline="\n")


def traces(kind):
    activate()
    import check_sage6 as check
    if kind == "fixed":
        sys.path.insert(0, str(TARGET))
    import time
    start = time.perf_counter()
    import agent
    elapsed = time.perf_counter() - start
    if kind == "reference":
        agent.ENGINE.tune[:] = ACTIVE
    else:
        assert agent.BUILD == LABEL and check.settings_match(TARGET)
        assert Path(agent.zsearch.__file__).parent == TARGET
    assert agent.TB is not None and agent.ENGINE.tt.nbytes == 128 * 1024**2
    rows = list(check.traces(agent))
    assert len(rows) == 24
    print(kind, "import", round(elapsed, 3), "seconds", sum(v["nodes"] for v in rows), "nodes")
    (BUILD / (kind + ".json")).write_bytes(json.dumps(rows, sort_keys=True).encode())
    if kind == "fixed":
        import chess
        for b in (chess.Board(), chess.Board("7k/8/8/8/8/2K5/8/R7 w - - 0 1")):
            agent.ENGINE.new_game()
            m = agent.get_move(b.fen(), 3000)
            assert b.parse_uci(m) and not agent.ENGINE.last_info.get("fallback")
        assert agent.ENGINE.last_info.get("tablebase")


def main():
    materialize()
    for kind in ("fixed", "reference"):
        subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), kind], check=True)
    assert sha(BUILD / "reference.json") == sha(BUILD / "fixed.json")
    print("Matched 24 histories", sha(BUILD / "fixed.json"))
    sys.path.insert(0, str(ROOT / "testing"))
    import package_engine
    data = package_engine.payload(TARGET)
    archive = BUILD / (LABEL + ".zip")
    with zipfile.ZipFile(archive.with_suffix(".tmp"), "w") as z:
        for name, body in sorted(data.items()):
            z.writestr(zipfile.ZipInfo(name, (2026,12,31,0,0,0)), body)
    with zipfile.ZipFile(archive.with_suffix(".tmp")) as z:
        assert {name: z.read(name) for name in z.namelist()} == data
    archive.with_suffix(".tmp").replace(archive)
    print(len(data), "files", sum(map(len, data.values())), "bytes unpacked", archive.name, sha(archive))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        main()
    else:
        traces(sys.argv[1])
