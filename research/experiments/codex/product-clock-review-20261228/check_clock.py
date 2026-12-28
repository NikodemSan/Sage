"""Light boundary tests. No JIT compilation or engines required."""
import ast
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_clock

def main(player):
    for fn,name in [(build_clock.agent,'agent.py'),(build_clock.search,'zengine.py')]:
        code=fn((player/name).read_text(encoding='utf-8'))
        compile(code,name,'exec')
    node,=[f for f in ast.parse(code).body if getattr(f,'name','')=='recovery_budget']
    context={}
    exec(compile(ast.Module(body=[node],type_ignores=[]),'test','exec'),context)
    fn=context['recovery_budget']
    eligible=(0,-20,1500.,60000,12000.)
    assert fn(*eligible)==(3000.,4500.)
    for col,val in [(0,None),(0,201),(1,-131),(1,-19),(1,100),(2,4800.),(2,0),(3,19999),(4,3000.)]:
        v=list(eligible)
        v[col]=val
        assert fn(*v)==(0.,0.)
    assert fn(200,130,1000,20000,10000)==(2000.,3000.)
    assert fn(-100,-130,1000,20000,10000)==(2000.,3000.)
    n=0
    for tm in [20000,25000,50000,100000,120000]:
        for hard in [4000,8000,16000,22000,28000]:
            for elapsed in range(1,14000,53):
                soft,cap=fn(0,-20,elapsed,tm,hard)
                if elapsed>=min(tm*.08,hard*.5):
                    assert soft==cap==0
                else:
                    assert elapsed<soft<cap<hard and cap<=3*elapsed and cap<=tm*.15
                n+=1
    print('Guard checks passed including',n,'clock combinations.')

if __name__=='__main__':
    main(Path(sys.argv[1]))
