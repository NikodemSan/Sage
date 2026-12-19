"""Post-hoc mechanism control. Scratch copies only. No promotion.
1. Disable only LMP at remaining depth one.
2. Restrict that diagnostic to principal-variation nodes there.
Same 1536 fresh boards and d1..4. Require identical d1 records.
"""
from pathlib import Path
import sys,shutil
R=Path(__file__).resolve().parent
tag=sys.argv[1]
cond={'nolmp':'depth != 1','pv':'(depth != 1 or not pv_node)'}[tag]
K=R/tag
K.mkdir()
for f in (R.parent/'net4-width512-regions11/k8').iterdir():
    if f.suffix in ('.npz','.py'):shutil.copyfile(f,K/f.name)
p=K/'zsearch.py'
s=p.read_text(encoding='utf8')
a='if depth <= 8 and legal >= lmp_limit:'
assert s.count(a)==1
p.write_text(s.replace(a,'if '+cond+' and depth <= 8 and legal >= lmp_limit:'),encoding='utf8')
s=(R/'probe.py').read_text().replace("K=R.parent/'net4-width512-regions11/k8'","K=R/tag").replace("'probe.jsonl'","(tag+'.jsonl')").replace("1<<4","1<<"+('4' if tag=='pv' else '8'))
exec(compile(s,'probe.py','exec'))
