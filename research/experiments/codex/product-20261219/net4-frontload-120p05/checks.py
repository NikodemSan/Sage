"""Verify the source, low-clock and taper boundaries before the match."""
from runner import *
from analysis import expected
import ast
plan,paths=validate(ROOT/'engines',ROOT/'evidence')
assert plan['weights']==dict.fromkeys(ARMS,referee.NET)
for f,h in plan['files']['pin'].items():
    b=(paths['pin']/f).read_bytes()
    oid=subprocess.check_output(['git','-C',str(REPO),'rev-parse',referee.BASE+':sage_epyc/'+f]).decode().strip()
    assert hashlib.sha1(f'blob {len(b)}'.encode()+bytes(1)+b).hexdigest()==oid
    assert (h!=plan['files']['frontload'][f])==(f=='agent.py')
env={}
src=(paths['pin']/'zengine.py').read_text()
exec(src[src.index('TM_MOVES_BASE ='):],env)
fn=next(n for n in ast.parse((paths['frontload']/'agent.py').read_text()).body if getattr(n,'name',None)=='_frontload')
exec(ast.unparse(fn),env)
count=0
for start in [0,1,15,16,17,37,70]:
    for turn in range(1,70):
        ply=start+2*(turn-1)
        for ms in [100,150,199,200,1000,3149,3150,14999,15000,15001,30000,75000,120000,125000]:
            soft,hard=env['budget'](ms,500,ply)
            for arm in ARMS:
                new=env['_frontload'](soft,ms,turn) if arm=='frontload' else soft
                s,h=expected(ms,ply,turn,arm)
                assert math.isclose(new,s) and hard==h and 0<new<=hard
                if ms<15000 or turn>=36:assert soft==new
                count+=1
print('Source blobs, one-file delta and',count,'clock cases verified')
referee.self_test()
