"""Generate isolated probe code from stock 6.5, never patch the player in place."""
import hashlib, json, os, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BUILD = HERE / "build"
PIN = "d2d608d0a479e1835da2a690751f24feaf8a2b86"
NET = "ae95185347ce0efaeaa2a2ae6211a1584d37c9219c04de5c8eaa7faf65b79e71"
BOOK = HERE / "openings.json"
CORES = [0, 2, 4, 6, 8, 10]
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def activate(cpu=0):
    import ctypes
    k = ctypes.windll.kernel32
    k.GetCurrentProcess.restype = ctypes.c_void_p
    k.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    if not k.SetProcessAffinityMask(k.GetCurrentProcess(), 1 << cpu):
        raise ctypes.WinError()
    for name in list(os.environ):
        if name.startswith(("SAGE_", "NUMBA_")):
            del os.environ[name]
    os.environ["SAGE_NUMBA_CACHE"] = "0"
    sys.path[:0] = [str(BUILD), str(ROOT), str(ROOT / "testing")]

def replace(s, before, after):
    assert s.count(before) == 1, before
    return s.replace(before, after)


def save(s, driver=None):
    BUILD.mkdir(exist_ok=True)
    (BUILD/'zsearch.py').write_text(s,encoding='utf8',newline='\n')
    (BUILD/'params.json').write_bytes((ROOT/'params.json').read_bytes())
    if driver is None:
        driver = (ROOT/'zengine.py').read_text(encoding='utf8')
    (BUILD/'zengine.py').write_text(driver,encoding='utf8',newline='\n')

def verify(agent):
    import check_sage65 as check
    import zsearch
    assert Path(zsearch.__file__).parent == BUILD and check.settings_match()
    assert agent.WEIGHTS == NET and agent.ENGINE.tt.nbytes == 128 << 20
    got = json.loads(json.dumps(list(check.traces(agent))))
    want = json.loads((ROOT/"testing"/"sage65-fixtures.json").read_bytes())["fixtures"]
    assert len(got) == len(want) == 24
    for a,b in zip(got, want):
        if a != b:
            raise RuntimeError((a,b))
    print("Verified stock on 24 histories", sum(r["nodes"] for r in got), flush=True)
