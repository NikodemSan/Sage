"""Freeze selection independent of any reference analysis or model predictions."""
import random,ctypes,sys,hashlib
from collections import Counter
import chess
from sample import S,decode,sorted_candidate,extract
from prefix import R,save,read,sha
def make():
    pid=ctypes.c_void_p(-1)
    assert ctypes.windll.kernel32.SetProcessAffinityMask(pid,1<<10)
    assert ctypes.windll.kernel32.SetPriorityClass(pid,0x4000)
    for fn,h in read(R/'format-sha256.json').items():assert sha((R/fn).read_bytes())==h
    seed=181233
    rng=random.Random(seed)
    used=set()
    out=[]
    cap=[]
    for s in read(R/'sampled.json')['frames']:
        i=s['frame']
        buf=(S/f'frame{i}.zst').read_bytes()
        assert sha(buf)==s['info']['sha256']
        c=Counter()
        pool=[]
        for j,line in enumerate(decode(buf).split(b'\n')[1:-1],1):
            rec=__import__('json').loads(line)
            e=sorted_candidate(rec,c)
            if e is None:continue
            try:pair=extract(rec,e,c)
            except (ValueError,AssertionError):
                c['invalid']+=1
                continue
            if pair:
                b=chess.Board(rec['fen']+' 0 1')
                count=b.occupied.bit_count()
                if count>=7:
                    pool.append(dict(frame=i,line=j,fen=b.fen(),child=pair,knodes=e['knodes'],depth=e['depth'],pieces=count,white=b.turn))
        assert dict(c)==s['counts'],i
        rng.shuffle(pool)
        take=0
        dup=0
        for row in pool:
            signatures=[' '.join(fen.split()[:2]) for fen in [row['fen'],row['child'][0][0],row['child'][1][0]]]
            if len(set(signatures))!=3 or used.intersection(signatures):
                dup+=1
                continue
            used.update(signatures)
            for fen,cp,m,u in row['child']:
                b=chess.Board(row['fen'])
                b.push_uci(m)
                assert b.fen()==fen and b.is_valid()
                b.push_uci(u)
                assert b.is_valid()
            row['i']=len(out)
            out.append(row)
            take+=1
            if take==96:break
        assert take==96
        cap.append([i,len(pool),dup])
    assert len(out)==1536 and len(used)==4608
    save(R/'probes.json',out)
    save(R/'selection.json',dict(records=len(out),seed=seed,python=sys.version,chess=chess.__version__,counts=cap,
            files={f:sha((R/f).read_bytes()) for f in ['format-sha256.json','make_probes.py','probes.json','LABEL-PLAN.md']}))
    print('frozen',len(out),'pairs',sum(r['pieces']>=21 for r in out),'with at least 21 pieces')
if __name__=='__main__':make()
