from pathlib import Path
import json,hashlib,sys,subprocess
R=Path(__file__).resolve().parent
import re
dest=R.parent/'sage-public-research'/'research'/'experiments'/'codex'/'ryzen'/R.name
paths=[p for p in R.iterdir() if p.is_file() and p.suffix in {'.md','.json','.py'}]
paths+=list((R/'raw').glob('*.json'))
for dn in ['engines']:paths+=list((R/dn).glob('*/*.py'))
assert len(list((R/'raw').glob('*.json')))==230+len(json.loads((R/'more.json').read_bytes())['jobs'])
items={}
for path in paths:
    raw=path.read_bytes()
    if path.suffix=='.py':compile(raw,str(path),'exec')
    if path.suffix=='.json':json.loads(raw)
    deny=rb'(?i)\b[a-z]:[\\/]|/users/|/home/|github_pat|gh[pousr]_\w{10}|sk-[\w-]{16}|api[_-]?key|password|bearer |credential|private key|hostname|computername|userprofile|\.codex|tailscale|token[=:]'
    if path.name!='pack.py':assert not re.search(deny,raw),path
    items[path.relative_to(R).as_posix()]=raw
for link in re.findall(r'\]\(([^)]+)\)',items['REPORT.md'].decode()):
    if not link.startswith('https://'):assert (R/link).exists(),link
for k,raw in items.items():
    t=dest/k;t.parent.mkdir(parents=True,exist_ok=True)
    if not t.exists():t.open('xb').write(raw)
    assert t.read_bytes()==raw
for link in re.findall(r'\]\(([^)]+)\)',items['REPORT.md'].decode()):
    if not link.startswith('https://'):assert (dest/link).exists(),link
manifest=''.join(hashlib.sha256(v).hexdigest()+'  '+k+'\n' for k,v in sorted(items.items())).encode()
if not (dest/'SHA256SUMS').exists():(dest/'SHA256SUMS').open('xb').write(manifest)
assert (dest/'SHA256SUMS').read_bytes()==manifest
for line in manifest.decode().splitlines():
    digest,name=line.split('  ')
    assert hashlib.sha256((dest/name).read_bytes()).hexdigest()==digest
print(len(items),sum(map(len,items.values())),hashlib.sha256(manifest).hexdigest())
print(subprocess.check_output([sys.executable,'-B','verify.py'],cwd=dest).decode().splitlines()[-1])
