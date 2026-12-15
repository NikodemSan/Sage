"""Freeze a paired test of the measured two-patch throughput gain against London v9."""

import ast
from pathlib import Path
import shutil
import sys

def replace(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new)


def prepare(match):
    root = match.parent
    prior = root / "net4-pawn-key-v9-120p05"
    occupancy = root / "net4-occupancy-vs-pin-120p05"
    for name in ("launch_check.py", "pawn-key.patch", "occupancy.patch"):
        shutil.copy2(occupancy / name, match / name)
    for name in ("plan.json", "review.json", "SUMMARY.json"):
        shutil.copy2(occupancy / "evidence" / name, match / f"screen-{name}")

    tree = ast.parse((occupancy / "openings.py").read_text(encoding="utf-8-sig"))
    lines = ast.literal_eval(tree.body[1].value)
    assert len(lines) == 36
    lines = [line for index, line in enumerate(lines) if index % 3 != 1]
    with (match / "openings.py").open("x", encoding="utf-8", newline="\n") as stream:
        stream.write('"""Twenty-four openings from the earlier self-play book, fresh against v9."""\n\nLINES = (\n')
        for line in lines:
            stream.write(f"    {line!r},\n")
        stream.write(")\n")

    referee = (prior / "referee.py").read_text(encoding="utf-8").replace('"pawn-key"', '"faster"')
    (match / "referee.py").write_text(referee, encoding="utf-8", newline="\n")
    code = (prior / "runner.py").read_text(encoding="utf-8").replace('"pawn-key"', '"faster"')
    code = replace(code, 'PRIOR = ROOT.parent / "net4-incremental-pawn-key"',
                   'PRIOR = ROOT.parent / "net4-pawn-key-v9-120p05"\n'
                   'OCCUPANCY = ROOT.parent / "net4-occupancy-vs-pin-120p05"')
    code = replace(code, 'ROOT / "v9-source"', 'PRIOR / "v9-source"')
    code = replace(code, '"openings.py", "pawn-key.patch")',
                   '"openings.py", "pawn-key.patch", "occupancy.patch", "launch_check.py", "prepare.py",\n'
                   '           "screen-plan.json", "screen-review.json", "screen-SUMMARY.json")')
    code = replace(code, '    for name in CHANGED:\n        shutil.copyfile(PRIOR / "engines" / "candidate" / name, paths["faster"] / name)',
                   '    for name in CHANGED:\n        shutil.copyfile(OCCUPANCY / "engines" / "combined" / name, paths["faster"] / name)')
    code = replace(code, '    prior = read_json(PRIOR / "plan.json")["engines"]\n'
                         '    for arm, label in zip(ARMS, ("pin", "candidate")):\n'
                         '        assert all(fingerprints[arm][name] == expected for name, expected in prior[label].items())',
                   '    expected = read_json(OCCUPANCY / "evidence" / "plan.json")["files"]["pin"]\n'
                   '    assert fingerprints["pin"] == expected\n'
                   '    final = read_json(ROOT / "screen-plan.json")["files"]["combined"]\n'
                   '    assert all(fingerprints["faster"][name] == digest for name, digest in final.items())')
    code = replace(code, '    positions = set()\n',
                   '    positions = set()\n'
                   '    played_vs_v9 = {tuple(g["fen"].split()[:4])\n'
                   '                    for lane in read_json(PRIOR / "evidence" / "plan.json")["schedule"].values() for g in lane}\n')
    code = replace(code, '        assert key not in positions', '        assert key not in positions and key not in played_vs_v9')
    code = replace(code, '"question": "Does the incremental pawn-correction key improve Sage score against London v9 at 120+0.5?"',
                   '"question": "Does the incremental pawn-key and occupancy build score better against London v9 at 120+0.5?"')
    code = replace(code, '"pawn_key_patch_sha256": sha(ROOT / "pawn-key.patch")',
                   '"pawn_key_patch_sha256": sha(ROOT / "pawn-key.patch"),\n'
                   '                   "occupancy_patch_sha256": sha(ROOT / "occupancy.patch")')
    code = replace(code, '        "report": "All outcomes', '        "advance": {"minimum_paired_advantage": 0.02, '
                   '"lower_95_bound_strictly_above": 0.0},\n        "report": "All outcomes')
    code = replace(code, '        result.update(score_fractions=', '        advanced = treatment - baseline >= plan["advance"]["minimum_paired_advantage"] and limits[500] > 0\n'
                   '        result.update(advance_for_confirmation=advanced, score_fractions=')
    (match / "runner.py").write_text(code, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]).resolve())
