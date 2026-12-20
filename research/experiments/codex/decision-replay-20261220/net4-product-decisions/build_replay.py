"""Prepare a private node-controlled copy of the two archived Product modules."""
import ast
from inventory import R,D,G,O,NET,sha,read,store,HELD
SRC=O.parent/'engines/trial'
TARGET=R/'replay-engine'
def one(text,old,new):
    assert text.count(old)==1,old
    return text.replace(old,new)
def adapt(name,s):
    if name=="zsearch.py":
        s=one(s,"""        with objmode(now="f8"):
            now = time.perf_counter()
        if now >= tinfo[0]:""","""        # Recorded node boundary when the diagnostic is enabled.
        if tinfo[1] != 0.0:
            current = float(sinfo[SI_NODES])
        else:
            with objmode(now="f8"):
                now = time.perf_counter()
            current = now
        if current >= tinfo[0]:""")
    elif name=="zengine.py":
        s=one(s,'        self.killers[:] = 0', '''        diag = getattr(self, "replay_limit", None)
        self.tinfo[1] = int(diag is not None)
        self.killers[:] = 0''')
        s=one(s,'            iter_prev = prev_score','''            if diag is not None:
                # Never interrupt a completed iteration. The hard check occurs every 256 nodes.
                self.tinfo[0] = float(diag[0]) if depth > diag[1] else float(1 << 60)
            iter_prev = prev_score''')
        s=one(s,'            if elapsed > limit:', '''            if diag is not None:
                if depth >= diag[1] and int(self.sinfo[zs.SI_NODES]) >= diag[0]:
                    break
            elif elapsed > limit:''')
        s=one(s,'            remaining_ms = max(0.0, (self.tinfo[0] - time.perf_counter()) * 1000.0)', '''            if diag is not None:
                # Cannot reproduce a secondary time allowance from a combined node count.
                self.last_info["rescue_possible"] = True
                return zb.move_to_uci(best_move), best_score, last_depth
            remaining_ms = max(0.0, (self.tinfo[0] - time.perf_counter()) * 1000.0)''')
    ast.parse(s)
    return s
def build():
    assert sha(O/'plan.json')==HELD[O/'plan.json']
    files=read(O/'plan.json')['files']['trial']
    assert files['weights.npz']==NET['trial']
    for name,h in files.items():assert sha(SRC/name)==h,name
    TARGET.mkdir(exist_ok=True)
    out={}
    for name in ('sl_spec.py','zboard.py','zengine.py','zeval.py','zsearch.py','agent.py','weights.npz'):
        src=SRC/name
        data=adapt(name,src.read_text(encoding='utf8')).encode() if name in ('zengine.py','zsearch.py') else src.read_bytes()
        p=TARGET/name
        if not p.exists():
            with p.open('xb') as f:f.write(data)
        assert p.read_bytes()==data
        out[name]=sha(p)
    store(R/'modules.json',dict(base=HELD[O/'plan.json'],source={k:files[k] for k in out},
          files=out,builder=sha(R/'build_replay.py')))
    print('verified',len(files),'source files. Private modules',sha(R/'modules.json'))
if __name__=='__main__':
    assert __debug__
    build()
