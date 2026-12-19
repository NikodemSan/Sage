"""Bind match, hashes, replay, result and descriptive analysis together locally."""
import json,sys,hashlib,shutil
from pathlib import Path
p=Path(sys.argv[1]).resolve()
e=p/'evidence'
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
read=lambda path:json.loads(path.read_bytes())
assert read(e/'job-status.json')['status']=='verified'
s=read(e/'SUMMARY.json')
assert s['usable_as_strength_screen'] and (p/'REPORT.md').exists()
assert sha(e/'plan.json')==s['plan_sha256']==read(p/'profile.json')['hash']['plan']
assert read(p/'profile.json')['hash']['summary']==sha(e/'SUMMARY.json')
assert len(read(p/'pairs.json'))*2==s['games']
profile=p/'profile_match.py'
if not profile.exists():shutil.copyfile(Path(__file__).with_name('profile_match.py'),profile)
assert sha(profile)==read(p/'profile.json')['hash']['script']
log=(p/'recount.log').read_bytes()
if log.startswith(b'\xff\xfe'):out=log.decode('utf-16')
else:out=log.decode('utf-8-sig')
assert f"all {s['games']} games verified" in out
assert 'Independent 50k pairs bootstrap percent' in out
files={f.relative_to(p).as_posix():sha(f) for f in p.rglob('*') if f.is_file() and f.suffix in ('.py','.npz','.md','.log','.json','.jsonl','.pgn','.txt','.rtbw','.rtbz') and f.name!='postmatch-sha256.json'}
with (p/'postmatch-sha256.json').open('x') as fp:json.dump(files,fp,sort_keys=True,indent=2)
print(len(files),sha(p/'postmatch-sha256.json'))
