from pathlib import Path
import json,shutil,subprocess,hashlib,numpy as np,chess
R=Path(__file__).resolve().parent
P=R.parent/'net4-width512-packed'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def put(p,s):p.write_text(s,encoding='utf8',newline='\n')
pin='5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38'
assert sha(P/'k8/weights.npz')=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
for p in (P/'k8').glob('*.py'):
    assert p.read_bytes()==subprocess.check_output(['git','-C',str(R.parent/'sage-public-research'),'show',pin+':sage_epyc/'+p.name])
for f,h in read(P/'sha256.json').items():assert sha(P/f)==h,f
for f in ['test.json','counter8-verified.jsonl','pin.jsonl']:shutil.copyfile(P/f,R/f)
for d in ['k8','phase']:shutil.copytree(P/'k8',R/d,ignore=shutil.ignore_patterns('__pycache__'))
roots=read(P/'roots.json')
seen=set()
for count,n in [(14,12),(15,6),(12,6)]:
    for r in read(R/'test.json'):
        g=(r['source'],r['cpu'],r['game'])
        if g in seen or len(chess.Board(r['fen']).piece_map())!=count:continue
        seen.add(g)
        roots.append(dict(i=len(roots),fen=r['fen'],moves=[],game=g,pieces=count))
        n-=1
        if n==0:break
    assert n==0
put(R/'roots.json',json.dumps(roots,indent=1))
z=dict(np.load(P/'k8/weights.npz'))
z['w1']=np.concatenate([z['w1'][:-1],z['w1']])
meta=json.loads(str(z['metadata']))
meta['contract'].update(inputs=12288,phase_split=14,name='clone512-phase-only',king_buckets=8)
meta['timing_clone_only']=True
z['metadata']=np.array(json.dumps(meta,sort_keys=True))
np.savez(R/'phase/weights.npz',**z)
def replace(s,x,y):
    assert s.count(x)==1,x
    return s.replace(x,y)
p=R/'phase/zeval.py'
s=p.read_text()
s=replace(s,'        acc[ply,side,h+2]=0;','        if count<14: acc[ply,side,h+1]+=8\n        acc[ply,side,h+2]=0;')
s=replace(s,'newbucket=region(sq,nb);','newbucket=region(sq,nb)+(bucket&8);')
s=replace(s,'    promoted=promo+', '''    if acc[ply,0,h+15]==14 and (captured or (m&F_EP)):
        # Deltas here are discarded on the forced refresh.
        for side in range(2):
            acc[child,side,h+1]+=8
            acc[child,side,h+2]=1
    promoted=promo+''')
put(p,s)
s=(P/'worker.py').read_text().replace('k=8\n',"k=16 if arm=='phase' else 8\n").replace('i=1 if n>=8 else n','i=n%8')
s=s.replace('    b=chess.Board()\n    e.game_hashes=[]',"""    if 'pieces' in item:
        item['hist']=[]
        continue
    b=chess.Board()
    e.game_hashes=[]""")
s=s.replace('    if arm==\'packed\':return sl.view(np.int16)[:,:512].astype(np.int32)\n','')
s=s.replace('acc[0,:,513]!=acc[1,:,513]','(acc[0,:,513]%8)!=(acc[1,:,513]%8)')
s=s.replace('            result=score(acc,1)', '''            if k==16:
                nc=len(b.piece_map())-int(b.is_capture(c))
                assert np.all(acc[0,:,513]//8==int(len(b.piece_map())<14))
                assert np.all(acc[1,:,513]//8==int(nc<14))
                if nc==13 and b.is_capture(c):assert np.all(acc[1,:,514]==1)
            result=score(acc,1)''')
s=s.replace("assert len(it)==15 and it[-1]['depth']==15 and not info['stats']['stop']", "assert (len(it)==15 or abs(ret[1])>20000) and not info['stats']['stop']")
put(R/'worker.py',s)
s=(P/'run.py').read_text().replace("'packed'","'phase'").replace(",'micro.py','micro.json'","").replace('range(16)','range(24)').replace('%16','%24')
s=s.replace("    schedule=list(jobs())","    ref+=[None]*24\n    schedule=list(jobs())")
s=s.replace("                    assert row['req']==task","                    if ref[task['i']] is None:ref[task['i']]=row['result']\n                    assert row['req']==task")
s=s.replace('%96','%144').replace('stdin=subprocess.PIPE','creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.PIPE')
put(R/'run.py',s)
manifest={p.relative_to(R).as_posix():sha(p) for p in R.rglob('*') if p.is_file()}
put(R/'inputs.json',json.dumps(dict(pin=pin,hashes=manifest),indent=1))
print(len(roots),sha(R/'phase/weights.npz'),(R/'phase/weights.npz').stat().st_size)

