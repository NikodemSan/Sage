from policy import cutoff_value
from build import read,R,BASE,sha,save,lock
import random
def cases():
    rng=random.Random(21122603)
    ends=[-32001,-32000,-30000,-29001,-29000,-28999,-1,0,1,28999,29000,29001,30000,32000]
    for b in ends+list(range(-249,250)):
        for s in ends+[b-1,b,b+1,b+2,b+3,b+250]:
            for h in [False,True]:
                yield s,b,h
    for _ in range(50000):yield rng.randint(-32000,32000),rng.randint(-32000,32000),bool(rng.getrandbits(1))
def check(f):
    n=changed=0
    for s,b,h in cases():
        y=f(s,b,h,29000);n+=1
        assert (s>=b)==(y>=b)
        assert y==(s if h or s<=b or abs(b)>=29000 or abs(s)>=29000 else (s+b)//2)
        if y!=s:changed+=1
    return n,changed
if __name__=='__main__':
    assert __debug__ and read(R/'lock.json')==lock()
    n,changed=check(cutoff_value)
    trial=(R/'trial/zsearch.py').read_text()
    assert trial.count('cutoff_value(')==3
    assert (R/'trial/zengine.py').read_bytes()==(BASE/'zengine.py').read_bytes()
    assert 'sinfo[13]' not in trial and 'self.arm_code' not in trial
    out=dict(n=n,changed=changed,lock=sha(R/'lock.json'))
    if (R/'sanity.json').exists():assert out==read(R/'sanity.json')
    else:save(R/'sanity.json',out)
    print(out)
