import json
from pathlib import Path
import time

evidence = Path("evidence")
plan = json.loads((evidence / "plan.json").read_bytes())
end = time.monotonic() + 600
while time.monotonic() < end:
    status = json.loads((evidence / "job-status.json").read_bytes())
    if status["status"] != "running":
        raise RuntimeError(status)
    for cpu, schedule in plan["schedule"].items():
        first = next(game for game in schedule if game["arm"] == "epoch4")
        rows = [json.loads(line) for line in (evidence / f"cpu{cpu}" / "match.jsonl").read_text(encoding="utf-8").splitlines(keepends=True) if line.endswith("\n")]
        rows = [row for row in rows if row.get("pair") == first["round"]]
        if not rows:
            continue
        for row in rows[:2]:
            assert row["event"] == "init" and row["accepted"], row
            assert row["ready"]["network"] == plan["weights"][row["engine"]], row
        for row in rows[2:]:
            assert row["event"] == "move" and row["failure"] is None, row
            if row["engine"] == "epoch4":
                assert not row["response"].get("fallback"), row
                proof = {"cpu": cpu, "round": first["round"], "imports": rows[:2], "epoch4_first_move": row}
                with (evidence / "epoch4-launch-verification.json").open("x", encoding="utf-8") as f:
                    json.dump(proof, f, indent=2)
                print(cpu, first["round"], row["response"]["move"])
                raise SystemExit(0)
    time.sleep(10)
raise TimeoutError("No verified epoch-four move within 10 minutes")
