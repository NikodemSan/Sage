"""Inspect the rejection caused by an illegal line, never repair or use it."""
from sample import *
bad=[]
for r in read(R/'sampled.json')['frames']:
    if not r['counts'].get('invalid'):continue
    c=Counter()
    for ln,line in enumerate(decode((S/f"frame{r['frame']}.zst").read_bytes()).split(b'\n')[1:-1],1):
        rec=json.loads(line)
        e=sorted_candidate(rec,c)
        if e is None:continue
        try:extract(rec,e,c)
        except (ValueError,AssertionError) as err:
            bad.append(dict(frame=r['frame'],ln=ln,msg=str(err),type=type(err).__name__,fen=rec['fen'],pvs=e['pvs'][:2]))
print(bad)
save(R/'invalid.json',bad)
