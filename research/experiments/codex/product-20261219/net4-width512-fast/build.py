from pathlib import Path
import json,hashlib,shutil
R=Path(__file__).resolve().parent
P=R.parent/'net4-width512-regions11'
M=R.parent/'net4-occupancy-vs-pin-120p05/engines'
V=R.parent/'net4-width512-packed'
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
for f in ['roots.json','pin.jsonl','test.json','counter8-verified.jsonl']:
    shutil.copyfile(P/f,R/f)
a=R/'fast'
b=R/'k8'
a.mkdir()
b.mkdir()
source={}
for f in [*(P/'k8').glob('*.py'),P/'k8/weights.npz']:
    name=f.name
    shutil.copyfile(f,b/name)
    src=f
    if f.suffix=='.py':
        assert f.read_text(encoding='utf8')==(M/'pin'/name).read_text(encoding='utf8')
        if name in ['zboard.py','zsearch.py']:
            src=M/'combined'/name
        else:assert (M/'pin'/name).read_bytes()==(M/'combined'/name).read_bytes()
    shutil.copyfile(src,a/name)
    source[name]=[src.relative_to(R.parent).as_posix(),sha(src)]
assert sha(a/'weights.npz')=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
s=(V/'worker.py').read_text()
s=s.replace('    for side in range(2):ze.ensure', '    for side in range(2):ze.ensure')
s=s.replace('    fenlist=[', '''    def verify_board(bd,st):
        if arm!='fast':return
        pkey=0
        occ=[0,0,0,0]
        for i,j in enumerate(zb.SQ120):
            p=int(bd[j])
            if p:
                occ[2*int(p>6)+i//32]|=1<<(i%32)
                if p==1 or p==7:pkey^=int(zb.Z_PIECE[p,j])
        assert (pkey&0x7fffffff)==int(st[zb.ST_PAWN_KEY])
        assert occ==[int(x)&0xffffffff for x in st[zb.ST_OCCUPANCY:zb.ST_OCCUPANCY+4]]
    fenlist=[''')
s=s.replace('        ze.nn_refresh(bd,acc,0,e.w1,e.b1)','        verify_board(bd,st)\\n        ze.nn_refresh(bd,acc,0,e.w1,e.b1)'.replace('\\n','\n'))
s=s.replace('            u=zb.move_to_uci(m)','            verify_board(bd,st)\n            u=zb.move_to_uci(m)')
s=s.replace('            zb.unmake_move(bd,st,undo,m)','            zb.unmake_move(bd,st,undo,m)\n            verify_board(bd,st)')
assert s.count('verify_board(bd,st)')==4
(R/'worker.py').write_text(s)
for name in ['report.py','run.py']:
    s=(V/name).read_text().replace('packed','fast').replace(",'micro.py','micro.json'",",'report.py'")
    (R/name).write_text(s)
files=[p for d in [a,b] for p in d.iterdir()]+[R/f for f in ['roots.json','pin.jsonl','test.json','counter8-verified.jsonl']]
(R/'inputs.json').write_text(json.dumps(dict(source=source,hashes={f.relative_to(R).as_posix():sha(f) for f in files}),indent=1))
