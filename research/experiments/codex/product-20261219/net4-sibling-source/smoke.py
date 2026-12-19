"""Offline checks of the archive consumer, split logic and resume path. No HTTP."""
from collections import Counter
import json,os,sys,tempfile
from pathlib import Path
from unittest.mock import patch
import pairs as p, policy as d, frames as f, quarantine as q, finish, build
from pairs import np

def reject(fn,*args):
    try:fn(*args)
    except (p.DataError,build.Paused):return
    raise AssertionError('accepted bad fixture')

def fixtures():
    probes=p.read(p.LABEL/'probes.json')
    selected=[probes[96*i] for i in range(16)]
    test=[d.pair_fixture(t) for t in selected]
    assert {t['white'] for t in selected}=={True,False}
    assert all(p.fast_pair(h,p.sorted_candidate(h,Counter()),Counter())==p.baseline(h,h['evals'][0]) for h in test)
    cut={'fen':'k7/8/8/8/8/8/8/K7 w - -','evals':test[0]['evals']}
    assert p.fast_pair(cut,cut['evals'][0],Counter()) is None
    for side in ('w','b'):
        sign=1 if side=='w' else -1
        pair=[{'cp':10*sign,'line':line} for line in (('e2e4 e7e5','d2d4 d7d5') if sign==1 else ('e7e5 e2e4','d7d5 d2d4'))]
        pair[1]['cp']=0
        row={'fen':'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR '+side+' KQkq -',
             'evals':[dict(depth=18,knodes=100,pvs=pair)]}
        ev=p.sorted_candidate(row,Counter())
        assert p.fast_pair(row,ev,Counter())[0][0][32]==-10
        pair[0]['cp']=9*sign
        assert p.sorted_candidate(row,Counter()) is None
        pair[0]['cp']=181*sign
        assert p.sorted_candidate(row,Counter()) is None
    return test

def artificial(task,records):
    plain=b'partial\n'+b'\n'.join(json.dumps(x).encode() for x in records)+b'\nnon-record'
    compressed=p.z.ZstdCompressor(write_checksum=True).compress(plain)
    z=p.header+len(compressed).to_bytes(4,'little')+compressed
    start=task['target']-100
    def request(a,b):
        assert a<=start+len(z) and b>=start
        return b'x'*max(0,start-a)+z[max(0,a-start):min(b-start,len(z))]+b'x'*max(0,b-start-len(z))
    return request

def main():
    tasks=d.design(d.SURVEY)
    assert len(tasks)==256 and tasks==d.design(d.SURVEY)
    assert all(sum(t['split']=='holdout' for t in tasks[i:i+16])==1 for i in range(0,256,16))
    selected=[next(t for t in tasks if t['split']==s) for s in ('holdout','train')]
    sample=fixtures()
    with tempfile.TemporaryDirectory(dir=p.ROOT) as work:
        root=Path(work)
        dest=root/'frames'
        dest.mkdir()
        records={}
        # 8 held examples. 8 train and a cross-frame repeat of each held candidate.
        for task,rows in zip(selected,[sample[:8],sample+sample[8:9]],strict=True):
            request=artificial(task,rows)
            fail=lambda a,b: (_ for _ in ()).throw(AssertionError('unexpected request'))
            reject(f.span,task,lambda a,b:b'')
            meta=f.fetch(dest,task,request)
            assert meta==f.fetch(dest,task,fail)
            reject(d.validate_span,task,dict(meta,bytes=d.MAX_FRAME+1))
            record=f.convert(dest,task,meta)
            assert record==f.convert(dest,task,meta)
            assert record['counts']['pair']==len(rows)
            records[task['i']]=record
        hold=finish.ordered(records,'holdout')
        _,keys,_=f.gather(dest,hold)
        # Force a collision on a low bit mask. Only exact members may match.
        values=np.unique(keys)
        hit=q.sieve(values,bits=4)
        assert np.array_equal(hit(np.array([int(values[0])^16,values[0]],dtype='<u8')),values[:1])
        # Check interruption followed by cache reconstruction and raw hold exclusion.
        prior=np.asarray([keys[0,1],keys[1,0],0],dtype='<u8')
        src=root/'original.keys'
        prior.tofile(src)
        parts=[dict(path=src.name,rows=3,sha256=p.sha(src))]
        def stop():raise build.Paused('test')
        with patch.object(q,'SCALE',root):
            reject(finish.previous,root,hold,parts,stop)
            hits,old=finish.previous(root,hold,parts,lambda:None)
            hits2,old2=finish.previous(root,hold,parts,lambda:None)
            assert len(hits)==2 and np.array_equal(hits,hits2) and old==old2
        groups={'validation':np.array([keys[2,2]],dtype='<u8')}
        arrays,excl=finish.assemble(root,records,groups,hits,old,lambda:None)
        assert arrays['holdout']['rows']==5 and arrays['train']['rows']==8
        finish.verify(root,dict(arrays=arrays,exclusions=excl),records,hits,full=False)
        corrupt=f.paths(dest,selected[0])[0]
        with corrupt.open('ab') as stream:stream.write(b'?')
        reject(f.fetch,dest,selected[0],fail)
        with patch.object(build,'PAUSE',root/'test.pause'):
            build.PAUSE.touch()
            reject(build.pause)
    print('Offline source tests passed. Both parent sides, reference packing, framing, roles, overlap, pause, resume and tampering.')
if __name__=='__main__':main()
