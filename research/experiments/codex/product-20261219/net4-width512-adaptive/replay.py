"""Reproduce exact searches. The only extra writes are taps and separate shadow rows."""
import os,sys,ctypes,subprocess,time,json,hashlib
from pathlib import Path
from prepare import R,D,sha,jsonfile,save
def confirm():
    for fn,h in jsonfile(R/'manifest.json')['local'].items():
        assert sha(R/fn)==h,fn
def lane(k):
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),1<<(k*2))
    for name in list(os.environ):
        if name.startswith('SAGE_'): del os.environ[name]
    os.environ.update(SAGE_NUMBA_CACHE='0',NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    sys.path.insert(0,str(D))
    import numpy as np,chess,numba,zengine,zboard as zb,zsearch as zs
    assert Path(zs.__file__).resolve()==D/'zsearch.py'
    assert zs.CORR_SIZE==16384 and zs.CORR_GRAIN==256
    def hash_board(b):
        bd,st,_,_=zb.new_state()
        zb.set_fen(bd,st,b.fen(en_passant='fen'))
        return int(zb.compute_hash(bd,st))
    def check(b,path,fen):
        q=b.copy(stack=False)
        for m in path:q.push_uci(m)
        assert q.is_valid() and not q.is_check() and q.fen()==fen,(q.fen(),fen)
        npkeys=[0,0]
        pk=0
        for sq,pc in q.piece_map().items():
            who=int(not pc.color)
            code=pc.piece_type+6*who
            sq120=21+sq%8+10*(sq//8)
            val=int(zb.Z_PIECE[code,sq120])
            if pc.piece_type==chess.PAWN:pk^=val
            else:npkeys[who]^=val
        side=int(not q.turn)
        key=hash_board(q)
        keys=[pk,npkeys[0]^npkeys[1],npkeys[side],npkeys[side^1]]
        for _ in range(2):
            if q.move_stack:
                q.pop()
                keys.append(key^hash_board(q))
        return key,[a&16383 for a in keys]+[-1]*(6-len(keys))
    with (R/f'queries-{k}.jsonl').open('x',encoding='utf8') as out:
        print(json.dumps(dict(lane=k,affinity=2*k,python=sys.version,numpy=np.__version__,numba=numba.__version__,
                              chess=chess.__version__,params=zs.PARAMS,tt_bits=zs.TT_BITS)),file=out,flush=True)
        for t in jsonfile(R/'roots.json')[k::6]:
            e=zengine.Engine(str(D/'weights.npz'))
            assert e.tt.nbytes==128*1024*1024 and e.w1.shape[1]==512 and e.corr.shape==(14,16384)
            e.tt.fill(0)
            root=t['root']
            b=chess.Board()
            for u in root['moves']:
                e.set_position(b.fen())
                b.push_uci(u)
            assert root['fen']==b.fen() and b.is_valid()
            e.probe_nodes=[c['node'] for c in t['events']]
            assert len(set(e.probe_nodes))==len(e.probe_nodes)
            assert all(0<n<=t['nodes'] for n in e.probe_nodes)
            e.probe_cap=0 if t['group']=='A' else 163840
            ret=e.search(root['fen'],1000000,1000000,max_depth=15 if t['group']=='A' else 64,allow_rescue=False)
            it=[{x:y for x,y in row.items() if x!='ms'} for row in e.last_info['iterations']]
            nodes=e.last_info['stats']['nodes']
            assert list(ret)==t['ret'] and it==t['it'] and nodes==t['nodes'],(k,t['group'],t['i'],ret,t['ret'],nodes,t['nodes'])
            for j,c in enumerate(t['events']):
                off=32+(1+j)*32
                v=e.sinfo[off:off+32].tolist()
                key,keys=check(b,c['path'],c['fen'])
                assert c.get('key',key)==key
                assert v[:8]==[1,key,len(c['path']),c['raw'],c['stand'],c['alpha'],c['beta'],0],(k,t['group'],t['i'],j,v[:8],c)
                assert v[8]//256==c['stand']-c['raw']
                assert v[16:22]==keys,(k,t['group'],t['i'],j,keys,v[16:22])
                assert max(abs(x) for x in v[8:15])<=16384
                c['features_q8']=v[8:15]
                c['indexes']=keys
            t['eligible_updates']=int(e.sinfo[13])
            assert t['eligible_updates']>0
            print(json.dumps(t),file=out,flush=True)
            del e
def main():
    confirm()
    assert not list(R.glob('queries-*.jsonl'))
    start=time.monotonic()
    workers=[]
    with (R/'workers.log').open('x') as log:
        for k in range(6):
            workers.append(subprocess.Popen([sys.executable,'-B',__file__,str(k)],creationflags=subprocess.CREATE_NO_WINDOW,stdout=log,stderr=log))
        codes=[p.wait() for p in workers]
    print(codes,round(time.monotonic()-start,3))
    assert not any(codes),'see workers.log'
    confirm()
    print('Replayed and verified 120 searches.')
if __name__=='__main__':
    if len(sys.argv)>1:lane(int(sys.argv[1]))
    else:main()

