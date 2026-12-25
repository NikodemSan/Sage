import sys
from resource_lane import pin
from build import R,verify,ARMS
import time


def warm(kind):
    assert __debug__ and kind in ARMS
    pin(10)
    verify([kind])
    folder=R/kind
    sys.path.insert(0,str(folder))
    t=time.perf_counter()
    import zengine
    e=zengine.Engine(str(folder/'weights.npz'))
    move,score,depth=e.search('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',100000,100000,max_depth=6)
    assert depth==6 and move
    print(kind,move,score,depth,round(time.perf_counter()-t,3))


if __name__=='__main__':
    for kind in sys.argv[1:]:
        warm(kind)
        assert len(sys.argv)==2
