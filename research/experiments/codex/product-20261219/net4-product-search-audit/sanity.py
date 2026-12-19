"""Quick source checks. No compilation, game play or probes with an engine."""
from pathlib import Path
import random,ast,math
from signal_update import update_signal
from build import BASE,source,patch,INPUTS,R,read,CASES,PRIOR
def round_signed(x,d):
    return (1 if x>=0 else -1)*math.floor(abs(x)/d+.5)
def signal():
    rng=random.Random(191242)
    for i in range(5000):
        mean,count,prev,p,c=(rng.randint(-1600,1600),rng.randrange(65),rng.randint(-1280,1280),
                             rng.randint(-600,600),rng.randint(-600,600))
        m,k,w=update_signal(mean,count,prev,p,c)
        assert k==min(64,count+1)
        v=16*max(-100,min(100,-p-c))
        assert m==mean+round_signed(v-mean,k)
        assert w==prev+round_signed(max(-1280,min(1280,v-m))-prev,4)
        assert (m,k,w)==tuple(v if j==1 else -v for j,v in enumerate(update_signal(-mean,count,-prev,-p,-c)))
        assert abs(m)<=1600 and abs(w)<=1280
    assert update_signal(0,0,0,30,10)==(-640,1,0)
    assert update_signal(0,64,0,100,-200)[2]>0
    assert update_signal(0,64,0,100,-50)[2]<0

def main():
    source()
    for name in INPUTS:
        if name.endswith('.py'):compile((R/name).read_bytes(),name,'exec')
    signal()
    en=(BASE/'zengine.py').read_text(encoding='utf8')
    z=(BASE/'zsearch.py').read_text(encoding='utf8')
    for probe in (False,True):
        e,s=patch(en,z,probe)
        for x in (e,s):ast.parse(x)
        assert s.count('update_signal(')==2
        assert s.count('SS_QUIET_STATIC]')==3
        assert s.count('history.shape[0] == 4:')==int(probe)*2
        assert e.count('self.history[2:, :] = 0')==1
        assert ('self.node_cap' in e)==probe
        assert s.count('negamax(')==z.count('negamax(')
        assert s.count('qsearch(')==z.count('qsearch(')
    panel=read(CASES)['cases']
    prior=read(PRIOR)
    assert len(panel)==len(prior)==720
    for i,(a,b) in enumerate(zip(panel,prior,strict=True)):
        assert a['id']==b['i']==i and a['picks'][0]['fen']==b['fen']
    print('Checked source pins, static insertions, 5000 signal samples, and 720 prior mappings.')
if __name__=='__main__':main()
