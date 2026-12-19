"""Adapt the archived direct runner for a single isolated clock intervention."""
from pathlib import Path
import shutil
r=Path(__file__).resolve().parent
d=r.parent/'net4-occupancy-vs-pin-120p05'
shutil.copyfile(d/'launch_check.py',r/'launch_check.py')
ref=(d/'referee.py').read_text().replace('combined','frontload')
ref=ref.replace('"tablebase": bool(info.get("tablebase"))}', '''"tablebase": bool(info.get("tablebase")),
                          "soft_ms": info.get("soft_ms"), "hard_ms": info.get("hard_ms"),
                          "partial": bool(info.get("partial_iteration_used"))}''')
(r/'referee.py').write_text(ref)
s=(d/'runner.py').read_text().replace('combined','frontload')
s=s[:s.index('PRIOR =')]+s[s.index('ARMS ='):]
s=s[:s.index('CHANGED =')]+'''CHANGED = ("agent.py",)
HARNESS = ("runner.py", "referee.py", "openings.py", "clock.patch", "select_starts.py", "screen.json",
           "calibrate.py", "projection.json", "launch_check.py", "checks.py", "analysis.py", "PLAN.md")


'''+s[s.index('def json_file'):]
s=s[:s.index('    original =')]+'''    import difflib
    git = ["git", "-C", str(REPO)]
    tree = subprocess.check_output(git+["ls-tree", "-r", referee.BASE+":sage_epyc"]).decode().splitlines()
    sources = []
    for row in tree:
        head, name = row.split("\\t")
        mode, kind, oid = head.split()
        assert kind == "blob" and not Path(name).is_absolute() and ".." not in Path(name).parts
        target = paths["pin"]/name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as f:
            f.write(subprocess.check_output(git+["cat-file","blob",oid]))
        sources.append(name)
    assert sha(paths["pin"]/"weights.npz")==referee.NET
    shutil.copytree(paths["pin"],paths["frontload"])
    path = paths["frontload"]/"agent.py"
    orig = path.read_bytes().decode()
    assert "\\r" not in orig
    anchor = "def get_move(fen:str,time_left_ms:int)->str:"
    target = "    move,score,depth=ENGINE.search(fen,soft,hard)"
    assert orig.count(anchor)==orig.count(target)==1
    modified = orig.replace(anchor, """# Each game has a fresh agent. Count calls from the supplied opening.
_own_turn = 0

def _frontload(soft, time_left_ms, turn):
    if time_left_ms < 15000:
        return soft
    if turn <= 14:
        scale = 1.0 + 0.30 * min(1.0, (15 - turn) / 5.0)
        return min(soft * scale, (time_left_ms - 150) * 0.25)
    if 21 <= turn <= 35:
        return soft * 0.88
    return soft

""" + anchor + """
    global _own_turn
    _own_turn += 1""").replace(target, "    soft = _frontload(soft, time_left_ms, _own_turn)\\n" + target)
    path.write_bytes(modified.encode())
    patch = difflib.unified_diff(orig.splitlines(True), modified.splitlines(True),"a/agent.py","b/agent.py")
    with (ROOT/"clock.patch").open("xb") as f:
        f.write("".join(patch).encode())
    fingerprints = {name:manifest(path,sources) for name,path in paths.items()}
    assert [name for name in sources if fingerprints["frontload"][name]!=fingerprints["pin"][name]]==list(CHANGED)
    selected = [z for z in read_json(ROOT/"screen.json")["audit"] if z["selected"]]
    assert len(selected)==len({z["code"] for z in selected})==36
'''+s[s.index('    schedules ='):]
s=s.replace('assert key not in positions and key not in previous_positions','assert key not in positions and board.fen()==selected[index]["fen"] and abs(selected[index]["cp"])<=35')
s=s[:s.index('        "question":')]+'''        "question": "Does moving clock from turns 21-35 to turns 1-14 improve Net 4 at 120+0.5?",
        "source": {"sage_epyc":referee.BASE, "patch_sha256":sha(ROOT/"clock.patch")},
'''+s[s.index('        "weights":'):]
s=s[:s.index('        "opening_selection":')]+'''        "opening_selection": "TWIC 1600 at ply 16. Distinct ECO, Stockfish 18 D16 within 35 cp, seed 151226. Paired.",
'''+s[s.index('        "schedule":'):]
s=s.replace('    if usable:\n        means', '''    if usable:
        from analysis import measure
        result["clock"] = measure(out, plan)
        means''')
s=s.replace('score >= plan["advance"]','result["clock"]["delivered"] and not terms["flag"] and score >= plan["advance"]')
s=s.replace('    print(json.dumps(result, indent=2','    print(json.dumps(result, indent=2')
(r/'runner.py').write_text(s)
