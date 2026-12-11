import sys; sys.path.insert(0,'..')
import importlib.util
src=open('../zengine.py').read()
ns={}
exec(src[src.index('def budget'):], ns)
budget=ns['budget']
print('clock_ms  ply   soft_ms  hard_ms  soft%clock hard%clock')
for clock in (100,500,1000,2000,3000,5000,10000,30000,60000,180000,300000):
    for ply in (0,40,120):
        s,h=budget(clock,500,ply)
        print(f'{clock:8d} {ply:4d} {s:9.1f} {h:8.1f} {100*s/clock:9.1f}% {100*h/clock:8.1f}%')
# clock trajectory simulation: no increment vs actual 500ms increment; time spent per move = f*soft or hard
for inc in (0,500,1000):
  for T in (10000,60000,180000):
    for spend in ('soft','hard','0.6soft'):
        t=T; ply=0; minleft=T; moves=0
        while moves<80:
            s,h=budget(int(t),500,ply)
            use = s if spend=='soft' else (h if spend=='hard' else 0.6*s)
            t = t-use
            if t<=0: break
            t+=inc; ply+=2; moves+=1; minleft=min(minleft,t)
        print(f'inc={inc:4d} start={T:6d} spend={spend:7s} after {moves} moves clock={t:8.0f}ms min={minleft:7.0f} {"FLAG" if t<=0 else ""}')
