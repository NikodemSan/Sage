from pathlib import Path
import json,hashlib,shutil
R=Path(__file__).resolve().parent
P=R.parent/'net4-width512-regions11'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
choice=json.loads((R/'micro.json').read_bytes())['choice']
assert choice in ('packed','narrow','wide','direct')
for f in ['roots.json','pin.jsonl','test.json','counter8-verified.jsonl']:
    shutil.copyfile(P/f,R/f)
A=R/'packed'
for d in (A,R/'k8'):shutil.copytree(P/'k8',d,ignore=shutil.ignore_patterns('__pycache__'))
assert sha(A/'weights.npz')=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
s=(A/'zeval.py').read_text(encoding='utf8')
def fix(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
fix('dst=acc[ply,side]; bias=','dst=acc[ply,side].view(np.int16); bias=')
fix('dst=acc[node,side]; src=acc[node-1,side]','dst=acc[node,side].view(np.int16); src=acc[node-1,side].view(np.int16)')
fix('output_dot(acc[ply,side],acc[ply,side^1],','output_dot(acc[ply,side].view(np.int16),acc[ply,side^1].view(np.int16),')
if choice=='packed':
    fix('@fixed((int32[::1], int32[::1], float64[::1], float64[::1], int64), fastmath=True)','@fixed((int16[::1], int16[::1], float64[::1], float64[::1], int64), fastmath=True)')
else:
    import ast
    src=(R/'micro.py').read_text()
    fn=next(f for f in ast.parse(src).body if isinstance(f,ast.FunctionDef) and f.name==choice)
    code=ast.get_source_segment(src,fn).replace('def '+choice+'(','def output_dot(')
    start=s.index('@fixed((int32[::1], int32[::1], float64[::1]')
    end=s.index('@fixed(',start+1)
    s=s[:start]+'@fixed((int16[::1], int16[::1], int16[::1], int16[::1], int64))\n'+code+'\n\n'+s[end:]
    fix('int16[:, ::1], float64[::1], int32','int16[:, ::1], int16[::1], int32')
    fix('np.zeros(8*513,np.float64)','np.zeros(8*513,np.int16)')
    p=A/'zsearch.py'
    zz=p.read_text(encoding='utf8')
    assert zz.count('int16[:, ::1], float64[::1], int32')==2
    p.write_text(zz.replace('int16[:, ::1], float64[::1], int32','int16[:, ::1], int16[::1], int32'),encoding='utf8',newline='\n')
    p=A/'zengine.py'
    z=p.read_text(encoding='utf8')
    assert z.count('astype(np.int16).astype(np.float64)')==1
    p.write_text(z.replace('astype(np.int16).astype(np.float64)','astype(np.int16)'),encoding='utf8',newline='\n')
(A/'zeval.py').write_text(s,encoding='utf8',newline='\n')
s=(P/'worker.py').read_text()
fix("k=int(arm[7:] if count else arm[1:])","k=8")
fix('from prepare import sha,region','''sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def region(s,k):return 2*(s//16)+(s%8//4)
def channels(acc,i):
    sl=acc[i,:,:512]
    if arm=='packed':return sl.view(np.int16)[:,:512].astype(np.int32)
    return sl''')
fix('acc[0,:,:512].tobytes()', 'channels(acc,0).tobytes()')
fix('acc[1,:,:512].tobytes()', 'channels(acc,1).tobytes()')
fix('assert np.array_equal(ref[0,:,:514],acc[1,:,:514]),(fen,u)','assert np.array_equal(channels(ref,0),channels(acc,1)) and np.array_equal(ref[0,:,512:514],acc[1,:,512:514]),(fen,u)')
fix('emit(dict(meta=meta,warm=search(0)))','''validation=checks()
    reference=json.loads((R/'counter8-verified.jsonl').read_text().splitlines()[0])
    assert validation['digest']==reference['digest'] and validation['checks']==reference['checks']
    emit(dict(meta=meta,warm=search(0),**validation))''')
(R/'worker.py').write_text(s,newline='\n')
s=(P/'run.py').read_text()
s=s[:s.index('    ref=[]')]+'''    head,*rows=map(json.loads,(R/'counter8-verified.jsonl').read_text().splitlines())
    assert len(rows)==48
    return [r['result'] for r in rows]
'''+s[s.index('def jobs():'):]
fix("'k11' if worker%2","'packed' if worker%2")
fix("'probe.py','counter8-verified.jsonl','counter11-verified.jsonl'","'build.py','counter8-verified.jsonl','micro.py','micro.json'")
(R/'run.py').write_text(s,newline='\n')
(R/'inputs.json').write_text(json.dumps(dict(hashes={p.relative_to(R).as_posix():sha(p) for p in R.rglob('*') if p.is_file() and p.suffix in ('.py','.json','.jsonl','.npz','.md')}),indent=2))
print(choice)
