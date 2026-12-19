from labels import R,sf,chess,subprocess,json,ctypes
import numpy as np
base=json.loads((R/'trace.json').read_bytes())
pv=[json.loads(l) for l in (R/'full.jsonl').read_text().splitlines()]
assert len(base)==len(pv)==48
out=[]
assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),1<<2)
with chess.engine.SimpleEngine.popen_uci(str(sf),creationflags=subprocess.CREATE_NO_WINDOW) as e:
    e.configure({'Threads':1,'Hash':32})
    for b,v in zip(base,pv):
        if b['ret'][0]==v['ret'][0]:continue
        r=dict(i=b['i'],fen=v['fen'],moves=[])
        for item in [b,v]:
            m=item['ret'][0]
            child=chess.Board(v['fen'])
            child.push_uci(m)
            row=dict(move=m,fen=child.fen())
            for n in [120000,500000]:
                info=e.analyse(chess.Board(child.fen()),chess.engine.Limit(nodes=n),game=object())
                assert info['nodes']>=n
                row[n]=dict(parentCp=-info['score'].relative.score(mate_score=30000),nodes=info['nodes'],depth=info['depth'],pv=[m.uci() for m in info['pv']])
            r['moves'].append(row)
        out.append(r)
res=dict(rows=out)
for n in [120000,500000]:
    a=np.zeros(48)
    for r in out:a[r['i']]=r['moves'][1][n]['parentCp']-r['moves'][0][n]['parentCp']
    w=np.random.default_rng(171226).multinomial(48,np.ones(48)/48,size=20000)
    res[n]=dict(mean=float(a.mean()),ci=np.percentile(w@a/48,[2.5,97.5]).tolist(),deltas=[int(a[r['i']]) for r in out])
    print(n,res[n])
(R/'grade.json').write_text(json.dumps(res,indent=2))
