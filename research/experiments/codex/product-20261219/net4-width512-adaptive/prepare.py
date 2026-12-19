"""Construct the passenger evaluator and verify archived files before doing any searches."""
import json,hashlib,os,shutil
from pathlib import Path
R=Path(__file__).resolve().parent
A=R.parent/'net4-width512-frontier'
B=R.parent/'net4-width512-influence'
F=R.parent/'net4-width512-fast'
D=R/'engine'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def jsonfile(p):return json.loads(p.read_bytes())
def lines(p):return [json.loads(x) for x in p.read_text().splitlines()]
def many(d,stem):
    return sorted([r for p in sorted(d.glob(stem+'-*.jsonl')) for r in lines(p)],key=lambda r:r['i'])
def save(name,x):
    with (R/name).open('x',encoding='utf8',newline='\n') as o:json.dump(x,o,indent=1)
def make_roots():
    ta=jsonfile(A/'trace.json')
    la={n:many(A,'sf'+n) for n in ('30000','120000')}
    tb=jsonfile(B/'roots.json')
    lb=many(B,'sf')
    rb=many(B,'run')
    assert len(ta)==48 and len(tb)==len(rb)==72
    roots=[]
    keys=set()
    j=48
    for i,t in enumerate(ta):
        assert t['i']==i
        events=[]
        for p in t['pairs']:
            for c in p['children']:
                temp={**c,'path':p['path']+[c['uci']]}
                for n in la:
                    sf=la[n][j]
                    assert sf['i']==j and sf['fen']==c['fen'] and (sf['nodes']>=int(n) or sf['mate'] is not None)
                    temp[n]=sf['cp']
                events.append(temp)
                keys.add(tuple(c['fen'].split()[:4]))
                j+=1
        assert len(events)==32
        roots.append(dict(group='A',i=i,root=t['root'],ret=t['ret'],it=t['it'],nodes=t['nodes'],events=events))
    assert j==len(la['30000'])==len(la['120000'])==1584
    assert len(keys)==1536
    j=0
    for i,(t,r) in enumerate(zip(tb,rb,strict=True)):
        assert i==r['i']==t['i']
        events=[]
        for e in r['events']:
            node,key,stand,beta,ply,raw,unused=e['arg']
            assert ply==len(e['path'])
            temp=dict(fen=e['fen'],path=e['path'],node=node,key=key,stand=stand,alpha=beta-1,
                      beta=beta,raw=raw,stratum=e['group'],carry=e['carry'])
            assert tuple(e['fen'].split()[:4]) not in keys
            for n in la:
                sf=lb[j]
                assert sf['i']==j and sf['fen']==e['fen'] and (sf[n]['nodes']>=int(n) or sf[n]['mate'] is not None)
                temp[n]=sf[n]['cp']
            events.append(temp)
            j+=1
        ref=r['ref']
        roots.append(dict(group='B',i=i,root=t,ret=ref['ret'],it=ref['it'],nodes=ref['stats']['nodes'],events=events))
    assert j==len(lb)==1084
    assert len(set(z['root']['fen'] for z in roots))==120
    assert max(len(z['events']) for z in roots)==32
    return roots

def prepare():
    inputs={}
    for d,fs in ((A,[A/'trace.json',*A.glob('sf*.jsonl')]),
                (B,[B/'roots.json',*B.glob('run-*.jsonl'),*B.glob('sf-*.jsonl')]),
                (F,[*(F/'fast').glob('*.py'),F/'fast/weights.npz'])):
        saved=jsonfile(d/'sha256.json')
        for p in fs:
            h=sha(p)
            name=p.relative_to(d).as_posix()
            assert h==saved[name],p
            inputs[p.relative_to(R.parent).as_posix()]=h
    assert sha(F/'fast/weights.npz')=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
    rs=make_roots()
    assert not D.exists()
    D.mkdir()
    save('roots.json',rs)
    size=2049+max(r['nodes'] for r in rs)
    for f in (F/'fast').iterdir():
        if f.suffix in {'.py','.npz'}:shutil.copyfile(f,D/f.name)
    def edit(name,changes):
        p=D/name
        s=p.read_text(encoding='utf8')
        for old,new in changes:
            assert s.count(old)==1,old
            s=s.replace(old,new)
        p.write_text(s,encoding='utf8',newline='\n')
    edit('zengine.py',[
        ('self.corr = np.zeros((2, zs.CORR_SIZE)','self.corr = np.zeros((14, zs.CORR_SIZE)'),
        ('        self.sinfo[:] = 0','''        self.sinfo[:] = 0
        self.sinfo[12] = self.probe_cap
        for j, node in enumerate(self.probe_nodes):
            self.sinfo[2048+node] = 1+j''')])
    # For the passive trial, reconstruct hashes by scanning nonpawns on update / sampled nodes only.
    # The live main 2 rows are never touched by this function.
    body='''@fixed((int8[::1],int32[::1],int64[::1],int32[:,::1],int64[::1],int64,int64,int64))
def probe_history(bd,st,hs,corr,sinfo,slot,diff,depth):
    wkey = np.int64(0)
    bkey = np.int64(0)
    for j in range(64):
        sq = SQ120[j]
        pc = bd[sq]
        if WP < pc <= WK:
            wkey ^= Z_PIECE[pc,sq]
        elif BP < pc <= BK:
            bkey ^= Z_PIECE[pc,sq]
    side = st[ST_SIDE]
    ply = st[ST_PLY]
    pos = st[ST_HISTLEN]+ply
    change1 = np.int64(0)
    change2 = np.int64(0)
    if ply>=1:
        change1 = hs[pos] ^ hs[pos-1]
    if ply>=2:
        change2 = hs[pos] ^ hs[pos-2]
    pk = np.int64(st[ST_PAWN_KEY])
    keys = (pk,wkey^bkey,wkey if side==WHITE else bkey,bkey if side==WHITE else wkey,change1,change2)
    off = 32 + slot*32
    if slot>0:
        sinfo[off+8] = corr[side,pk & (CORR_SIZE-1)]
    else:
        sinfo[13] += 1
    for j in range(6):
        if (j==4 and ply<1) or (j==5 and ply<2):
            if slot>0:
                sinfo[off+16+j]=-1
            continue
        ix = keys[j] & (CORR_SIZE-1)
        row = 2+side+2*j
        old = np.int64(corr[row,ix])
        if slot>0:
            sinfo[off+9+j]=old
            sinfo[off+16+j]=ix
        else:
            wt = min(depth+1,16)
            bound = min(128,max(-128,diff))
            v = (old*(64-wt) + bound*CORR_GRAIN*wt)//64
            corr[row,ix] = min(CORR_MAX,max(-CORR_MAX,v))


'''
    insert='@fixed((int32[:, ::1], int64, int64, int64))\ndef corrected'
    update='            corr_update(corr, side, pkey, best - raw, depth)'
    stand='        stand = corrected(corr, side, st[ST_PAWN_KEY], raw)'
    edit('zsearch.py',[
        ('SI_SIZE = 12',f'SI_SIZE = {size}'),
        ('    sinfo[SI_CHECK] += 1','''    if sinfo[12]>0 and sinfo[SI_NODES] >= sinfo[12]:
        sinfo[SI_STOP] = 1
        return
    sinfo[SI_CHECK] += 1'''),
        (insert,body+insert),
        (update,update+'\n            probe_history(bd,st,hs,corr,sinfo,0,best-raw,depth)'),
        (stand,stand+'''
        if sinfo[SI_NODES] < len(sinfo)-2048:
            tap = sinfo[2048+sinfo[SI_NODES]]
            if 0 < tap <= 32:
                off = 32+tap*32
                sinfo[off] += 1
                sinfo[off+1] = key
                sinfo[off+2] = ply
                sinfo[off+3] = raw
                sinfo[off+4] = stand
                sinfo[off+5] = alpha
                sinfo[off+6] = beta
                sinfo[off+7] = int(tt_hit)
                probe_history(bd,st,hs,corr,sinfo,tap,0,0)''')])
    local={p.relative_to(R).as_posix():sha(p) for p in [*D.glob('*'),*R.glob('*.py'),R/'PLAN.md',R/'roots.json'] if p.is_file()}
    save('manifest.json',dict(inputs=inputs,local=local))
    print('Prepared',len(rs),'roots',sum(len(r['events']) for r in rs),'queries',sum(r['nodes'] for r in rs),'nodes')
if __name__=='__main__':prepare()

