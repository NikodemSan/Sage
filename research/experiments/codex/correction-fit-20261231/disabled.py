"""Check that the stock route is recoverable in the candidate."""
import os, time
from build import activate, verify
from candidate_build import generate

if __name__ == '__main__':
    generate()
    activate()
    os.environ['SAGE_PARAMS']='CORR_FIT=0'
    start=time.monotonic()
    import agent, zsearch
    assert zsearch.CORR_FIT == 0
    print('Disabled import seconds',round(time.monotonic()-start,3))
    verify(agent)
