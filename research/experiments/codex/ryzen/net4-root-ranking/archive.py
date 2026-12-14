"""Clear the diagnostic trace before each aspiration call during archive priming."""
from probe import *
import prime
original=prime.run_case
audit=[]
def guarded(*a):
    import zsearch as zs
    saved=zs.negamax
    cumulative=0
    counts=[]
    def replay(*args):
        nonlocal cumulative
        s=args[9]
        if args[6]==1:
            counts.append(0)
        s[65:]=0
        v=saved(*args)
        assert s[65]<768
        counts[-1]+=int(s[65])
        return v
    zs.negamax=replay
    try:
        out=original(*a)
        audit.append(dict(case=a[0],counts=counts))
        return out
    finally:zs.negamax=saved
prime.run_case=guarded
if __name__=='__main__':
    if len(sys.argv)>1:
        worker(int(sys.argv[1]),sys.argv[2:])
        write(R/f'raw/prime-{sys.argv[1]}.json',dict(harness=sha(Path(__file__)),counts=audit))
    else:
        plan=read(R/'plan.json')
        jobs=[(i,[k for k in v if not (R/f'raw/{k}.json').exists()]) for i,v in enumerate(plan['lanes'])]
        jobs=[(i,v) for i,v in jobs if v]
        write(R/'archive-plan.json',dict(plan=sha(R/'plan.json'),script=sha(Path(__file__)),jobs=jobs,reason='Trace buffer across multiple aspiration calls could hit 768 records during priming. Reset only trace storage on each call, as already done on recorded roots. Require all previous logged search results.'))
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda v:subprocess.run([sys.executable,'-B',__file__,str(v[0]),*v[1]],check=True),jobs))

