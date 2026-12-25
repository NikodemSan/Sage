"""One Stockfish worker. Fresh hash per forced move, one CPU, with replayable traces."""
from build import R,SF,SF_SHA,JUDGE,read,sha,verify,persist
from play import board
from resource_lane import pin
import ctypes
import subprocess


def choices():
    cases=read(R/'cases.json')
    base=read(R/'cap_base.json')
    trial=read(R/'cap_trial.json')
    for a in (base,trial):
        assert a['meta']['lock']==sha(R/'inputs.json') and a['meta']['runner']==sha(R/'play.py')
    assert base['meta']['versions']==trial['meta']['versions']
    for j,(t,u,v) in enumerate(zip(cases,base['rows'],trial['rows'],strict=True)):
        assert j==t['slot']==u['slot']==v['slot'] and u['id']==v['id']==t['id']
        assert u['result']==t['control']
        m = u['result']['move']
        n = v['result']['move']
        if m!=n:
            yield j,t,m,n


def grade(sf,b,u):
    import chess.engine
    trace=[]
    mx=0
    with sf.analysis(b,chess.engine.Limit(nodes=JUDGE),game=object(),
                     root_moves=[b.parse_uci(u)]) as analysis:
        for info in analysis:
            mx=max(mx,int(info.get('nodes',0)))
            if info.get('upperbound') or info.get('lowerbound'):
                continue
            if not info.get('pv') or 'score' not in info or 'wdl' not in info:
                continue
            s=info['score'].pov(b.turn)
            trace.append(dict(cp=s.score(mate_score=10000),mate=s.mate(),
                wdl=list(info['wdl'].pov(b.turn)),depth=info['depth'],nodes=info['nodes'],
                pv=[m.uci() for m in info['pv'][:16]]))
    return dict(max_nodes=mx,trace=trace)


def validate(b,u,v):
    trace=v['trace']
    assert trace and (v['max_nodes']>=JUDGE or trace[-1]['mate'] is not None)
    last=0
    for it in trace:
        assert last<=it['nodes']<=v['max_nodes'] and it['depth']>0
        assert min(it['wdl'])>=0 and sum(it['wdl'])==1000 and it['pv'][0]==u
        last=it['nodes']
        cursor=b.copy()
        for m in it['pv']:
            cursor.push_uci(m)
    return max(enumerate(trace),key=lambda p:(p[1]['depth'],p[0]))[1]


def pin_engine(pid):
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.OpenProcess.restype=ctypes.c_void_p
    h=ctypes.c_void_p(k.OpenProcess(0x200|0x400,False,pid))
    assert h.value
    try:
        assert k.SetPriorityClass(h,0x40)
        assert k.SetProcessAffinityMask(h,ctypes.c_size_t(1<<10))
        assert k.GetPriorityClass(h)==0x40
    finally:
        k.CloseHandle(h)


def main():
    assert __debug__
    lane=pin(10)
    lock=verify()
    assert sha(SF)==SF_SHA
    todo=list(choices())
    import chess.engine
    dest=R/'work'/'judge'
    paths='play.py judge.py cap_base.json cap_trial.json rank-check.json'.split()
    assert read(R/'rank-check.json')['input']==lock
    with chess.engine.SimpleEngine.popen_uci(str(SF),creationflags=subprocess.CREATE_NO_WINDOW) as sf:
        name=sf.id['name']
        assert 'Stockfish 18' in name
        pin_engine(sf.transport.get_pid())
        opts={'Threads':1,'Hash':32,'UCI_ShowWDL':True}
        sf.configure(opts)
        meta=dict(lock=lock,lane=lane,options=opts,name=name,teacher=SF_SHA,nodes=JUDGE,
                  inputs={p:sha(R/p) for p in paths})
        persist(dest/'meta.json',meta)
        rows=[]
        for slot,t,base,trial in todo:
            b=board(t)
            path=dest/('%03d.json'%slot)
            order=sorted([base,trial])
            if not path.exists():
                scores={u:grade(sf,b,u) for u in order}
                persist(path,dict(meta=sha(dest/'meta.json'),slot=slot,id=t['id'],grades=scores))
            row=read(path)
            assert row['meta']==sha(dest/'meta.json') and row['id']==t['id'] and row['slot']==slot
            assert sorted(row['grades'])==order
            for u in order:
                validate(b,u,row['grades'][u])
            rows.append(row)
    persist(R/'judgements.json',dict(meta=meta,rows=rows))
    print('verified',name,len(rows),'different choices',2*len(rows),'grades',sha(R/'judgements.json'))


if __name__=='__main__':
    main()
