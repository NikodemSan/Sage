"""Single idle-priority replay. No equal-time conclusions from concurrent training."""
from pathlib import Path
import sys,os,json,time
R=Path(__file__).resolve().parent
sys.path.insert(0,str(R))
from prepare import P,L,put,doc,sha,read,STAGES
def run(tag):
    assert __debug__ and sys.version_info[:3]==(3,12,10) and tag in ('base','trial')
    spec=read(R/'frozen.json')
    assert spec['stages']==STAGES
    assert spec['source']==sha(P/'inputs.json') and spec['play']==sha(P/'play.py')
    assert spec['lane']==sha(P/'resource_lane.py') and spec['histories']==sha(L/'cases.json')
    assert spec['timing']==sha(L/'timing1.json')
    assert all(sha(R/n)==h for n,h in spec['scripts'].items())
    assert all(sha(R/tag/n)==h for n,h in spec['players'][tag].items())
    sys.path[:0]=[str(R/tag),str(P)]
    from resource_lane import pin
    lane=pin(8)
    os.environ['SAGE_NUMBA_CACHE']='0'
    from play import cases,play
    import zengine,zboard,zsearch,zeval,numpy as np,numba,llvmlite,chess
    from probe import empty
    for m in zengine,zboard,zsearch,zeval:
        assert Path(m.__file__).parent==R/tag
    assert zsearch.SI_SIZE==176 and zsearch.TT_BITS==23 and zsearch.CORRECTIONS and zsearch.FAST_LEGAL
    e=zengine.Engine(str(R/tag/'weights.npz'))
    assert e.mode==1 and e.tt.nbytes==128*2**20
    def calibration():
        x=[]
        for j in range(9):
            e.sinfo.fill(0)
            v=empty(e.sinfo,200000)
            assert v>0 and 199000<=sum(e.sinfo[16:64])<=200001
            x.append(int(sum(e.sinfo[64:112]))/int(sum(e.sinfo[16:64])))
        return x
    cal=calibration()
    src=cases()
    target=read(L/'timing1.json')['rows']
    rows=[]
    print('Probing',tag,round(min(cal),2),flush=True)
    for slot in spec['slots']:
        x=src[slot]
        data=play(e,x)
        assert data['result']==target[slot]['base']['result']
        v=e.sinfo
        assert v[12]==2
        n=len(STAGES)
        stages={k:[int(v[16+i]),int(v[64+i]),int(v[112+i])] for i,k in enumerate(STAGES)}
        counters=dict(zip(['moves','picker_entries','bulk_skips','bulk_entries','q_evasion_skips','illegal'],map(int,v[160:166]),strict=True))
        rows.append(dict(slot=slot,nodes=data['result']['nodes'],pieces=x['pieces'],
            cpu_ns=data['cpu_ns'],wall_ns=data['wall_ns'],stages=stages,counters=counters))
    doc(R/(tag+'.json'),dict(rows=rows,player=tag,lock=sha(R/'frozen.json'),calibration=cal,
        lane=lane,environment=[sys.version.split()[0],np.__version__,numba.__version__,llvmlite.__version__,chess.__version__]))
    print(tag,len(rows),sum(r['nodes'] for r in rows),'all exact',flush=True)
if __name__=='__main__':run(sys.argv[1])
