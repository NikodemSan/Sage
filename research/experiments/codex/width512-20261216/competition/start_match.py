"""Validate the frozen match and start it only on explicit request."""
from pathlib import Path
import argparse, json, os, subprocess, sys
ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
parser=argparse.ArgumentParser()
mode=parser.add_mutually_exclusive_group(required=True)
mode.add_argument('--dry-run',action='store_true')
mode.add_argument('--start',action='store_true')
args=parser.parse_args()
if not __debug__:
    raise RuntimeError('Run without -O to retain validation')
from runner import validate, sha, read_json, CPUS, TC, IMPORT_MS
from launch_check import free_gib
out=ROOT/'evidence'
planhash=(ROOT/'plan.sha256').read_text().strip()
assert sha(out/'plan.json')==planhash
plan,paths=validate(ROOT/'engines',out)
assert plan['lanes']==list(CPUS) and plan['timing']==TC and plan['games_planned']==144
assert TC==dict(initial_ms=120000,increment_ms=500,max_ply=600)
assert all(not (out/name).exists() for name in ('job-status.json','launch.json','SUMMARY.json'))
pre=read_json(out/'preflight-host.json')
for cpu in CPUS:
    item=read_json(out/f'preflight-cpu{cpu}.json')
    assert item['cpu']==cpu and item['fen']==plan['schedule'][str(cpu)][0]['fen']
    assert {r['engine'] for r in item['replies']}==set(paths)
    assert all(r['reply']['move'] and not r['reply']['fallback'] for r in item['replies'])
    assert max(item['imports_ms'].values())<=IMPORT_MS
free=free_gib()
needed=pre['initial_free_gib']-pre['minimum_free_gib']+1.5
print(f'Free memory {free:.2f} GiB. Measured preflight use plus 1.5 GiB reserve {needed:.2f} GiB.',flush=True)
if free<needed:
    raise SystemExit('Insufficient free memory for six lanes at present.')
cmd=[sys.executable,'-B',str(Path(os.environ['LOCALAPPDATA'])/'SageOps/benchmark.py'),'runner.py','engines','evidence']
check=json.loads(subprocess.check_output(cmd+['--dry-run']))
assert check['would_launch']==list(CPUS)
print('Validated 144 games and six cores.',check,flush=True)
if args.start:
    launched=subprocess.check_output(cmd)
    with (out/'launch.json').open('xb') as f: f.write(launched)
    print(launched.decode().strip(),flush=True)
    subprocess.run([sys.executable,'-B','launch_check.py','verify'],check=True)
