from pathlib import Path
from zipfile import ZipFile
import json
import shutil
import time

from screen import HOME, ROOT, OUT, link, pair, replay

output = ROOT / "recovery"
job = (output / "id.txt").read_text(encoding="utf-16").strip()
assert link.JOB.fullmatch(job)
plan = link.read_json(OUT / "plan.json")
assert link.read_json(HOME / "jobs" / (job+".json")) == dict(id=job, opening=1, model=plan["weights"]["candidate"], kind="pair")
receipt = HOME / "results" / (job+".json")
archive = receipt.with_suffix(".zip")
deadline = time.monotonic() + 3000
while not (receipt.is_file() and archive.is_file()):
    if time.monotonic() > deadline:
        raise TimeoutError("The ThinkPad reliability check is outstanding")
    time.sleep(10)
verified = replay(HOME, job)
for item in (receipt, archive):
    target = output / item.name
    shutil.copyfile(item, target)
    assert link.digest(target) == link.digest(item)
with ZipFile(archive) as bundle:
    returned = json.loads(bundle.read("plan.json"))
    for key in ("timing","weights","files","dependencies","harness","source","import_limit_ms","tt_mib_per_engine","threads"):
        assert returned[key] == plan[key]
    assert returned["schedule"] == {"0":pair(1, False)}
    rows = list(map(json.loads, bundle.read("cpu0/match.jsonl").splitlines()))
    verified["imports_s"] = [r["elapsed_ms"]/1000 for r in rows if r["event"] == "init"]
    verified["plies"] = [r["played"] for r in rows if r["event"] == "game"]
    verified["clean"] = (len(verified["imports_s"]) == 4 and max(verified["imports_s"]) <= 30
                         and verified["status"] == "verified" and all(verified["plies"])
                         and not any(r.get("failure") for r in rows))
link.publish_json(output / "verification.json",verified)
