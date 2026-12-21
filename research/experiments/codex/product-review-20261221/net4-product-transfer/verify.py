"""Independent reconstruction with python-chess and the older portable scorer."""
from transfer import R,D,C,read,sha,p,q,inputs,arms,np,chess,sys
s=D/'net4-product-opportunity'
assert sha(s/'scores.py')=='609ba11d867e6082d1871c05f4b8b651e256cdd32dd0839c4af6ad94e2aea297'
sys.path.insert(0,str(s))
from scores import infer,prep
result=read(R/'result.json')
assert sha(R/'scores.npz')==result['scores']
for name,checksum in result['inputs'].items():assert sha(D/name)==checksum
net,tables,lines,front,pv,record=inputs()
mod=dict(np.load(net));mod['w2']=mod['w2'].astype(np.int64)
z=dict(np.load(R/'scores.npz'))
levels=[];samples=0
def price(i,tag):
    r=lines[i][tag]
    a,b=[min(300,max(-300,r[k]['cp'])) for k in ('played','alt')]
    return min(300,max(-300,b-a))
maxerr=0
seen=0
for i,r in enumerate(lines):
    if 'first' not in r:continue
    b=chess.Board(r['decision']['fen'])
    q0=not b.is_check();q1=True;ok=True;valid=True
    for v in ('played','alt'):
        c=b.copy(stack=False)
        path=r['first'][v]['pv']
        move=c.parse_uci(path[0])
        assert path[0]==(r['alt'] if v=='alt' else r['decision']['move'])
        q0 &= not c.is_capture(move) and move.promotion is None
        c.push(move)
        if c.is_check() or len(c.piece_map())<7:valid=False;break
        if seen%13==0:
            levels.append(('first',seen,int(v=='alt'),c.fen()))
        if len(path)<2:ok=q1=False;continue
        reply=c.parse_uci(path[1])
        q1 &= not c.is_capture(reply) and reply.promotion is None
        c.push(reply)
        ok &= not c.is_check() and len(c.piece_map())>=7
    if not valid:
        while levels and levels[-1][1]==seen:levels.pop()
        continue
    assert i==z['id'][seen]
    assert z['tags'][seen].tolist()==[len(b.piece_map()),int(q0),int(q1),int(ok),int('second' in r)]
    if ok and seen%13==0:
        for u,v in enumerate(('played','alt')):
            c=b.copy(stack=False)
            for m in r['first'][v]['pv'][:2]:c.push_uci(m)
            levels.append(('after',seen,u,c.fen()))
    assert price(i,'first')==z['prices'][seen,0]
    if 'second' in r:assert price(i,'second')==z['prices'][seen,1]
    seen+=1
assert seen==len(z['id']) and len(set(z['groups']))==len({lines[i]['opening'] for i in z['id']})
for j,f in enumerate(front['fen']):levels.append(('leaf',j//2,j%2,f))
for i,r in enumerate(record):
    for j,u in enumerate(r['lines']):levels.append(('pv',i,j,u['fen']))
for tag,i,j,f in levels:
    p0=infer(mod,prep(f))
    assert p0==z[tag+'_parent'][i,j],(tag,i,j,p0)
    keys=p.boardkeys(np.asarray(q.encode(f),np.int16))
    for arm in arms:
        w=tables[arm]
        val=sum(w[k]*n for k,n in keys.items() if k<len(w))
        for suffix,factor in (('',1+w[0]/128),('_add',1)):
            err=abs(val+factor*p0-z[tag+'_'+arm+suffix][i,j])
            maxerr=max(err,maxerr)
        samples+=1
assert maxerr<1e-9
pc,quiet,ans,ok,special=z['tags'].T
primary=(quiet*ans)==1
def count(name,tag,keep,y):
    costs={}
    data=result['results'][name]
    for k in ['parent','placement','placement_add','counts','counts_add']:
        values=z[tag+'_'+k]
        truth=np.clip(y[keep],-300,300).astype(np.int64)
        chosen=values[keep]
        losses=np.where(chosen[:,1]>chosen[:,0],np.maximum(-truth,0),
            np.where(chosen[:,1]<chosen[:,0],np.maximum(truth,0),abs(truth)*.5))
        assert len(losses)==data['n'] and losses.mean()==data[k]['cost']
        costs[k]=losses
    for k in list(costs)+['counts_vs_placement']:
        g=costs['placement']-costs['counts'] if k=='counts_vs_placement' else costs['parent']-costs[k]
        assert g.mean()==data[k]['gain'] and (g>0).sum()==data[k]['better'] and (g<0).sum()==data[k]['worse']
for k,mask in dict(eligible=pc>=7,primary=primary,allquiet=quiet==1,forcing_reply=(quiet==1)&~primary,
        misc=quiet==0,mid=(pc>=21)&(pc<=28),mid_quiet=primary&(pc>=21)&(pc<=28),quiet_deep=primary&(special==1),
        all_deep=special==1,primary_comparable=primary&(ok==1)).items():
    count(k,'first',mask,z['prices'][:,int('deep' in k)])
count('after','after',primary&(ok==1),-z['prices'][:,0])
for n in (30,120):
    y=np.array(front['sf'+str(n)])
    count('leaf'+str(n),'leaf',(abs(y)<=300).all(1),y[:,1]-y[:,0])
a=pv['sf'][:,:,-1];count('pv500','pv',np.ones(1536,bool),a[:,1]-a[:,0])
for k in arms:
    assert result['results']['primary'][k]['gain']<.25 and not result['gate'][k]['rank'] and not result['gate'][k]['eval']
    assert abs(z['pv_'+k+'_add']-a).mean()==result['results']['pv500'][k+'_add']['mae']
o=dict(result=sha(R/'result.json'),verifier=sha(R/'verify.py'),scorer=sha(s/'scores.py'),eligible=seen,
      arms_checked=samples,positions=len(levels),maximum_error=maxerr,recount=len(result['results']))
p.write(R/'verified.json',o)
print(o)
