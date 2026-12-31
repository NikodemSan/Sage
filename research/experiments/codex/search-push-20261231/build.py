"""Generate isolated probe code from stock 6.5, never patch the player in place."""
import hashlib, json, os, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BUILD = HERE / "build"
PIN = "ee17b4baa4b6f6c41f09fbd2cf93e9024cf18b15"
NET = "ae95185347ce0efaeaa2a2ae6211a1584d37c9219c04de5c8eaa7faf65b79e71"
BOOK = HERE / "panel.json"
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


def base():
    assert sha(ROOT / 'weights.npz') == NET
    assert sha(BOOK) == 'b4ffd6fd83ce7356331c15c68578e5f26d62659c261375de58a6b2d9cb3d19c8'
    s = (ROOT/'zsearch.py').read_text(encoding="utf8")
    anchor = '        ("rootn", np.int64, (120 * 120 if ROOTORD else 8,)),'
    s = replace(s, anchor, anchor+'\n        ("switches", np.int64, (1,)),')
    anchor = '    state = work[0]\n    bd = state["bd"][:]'
    assert s.count(anchor) == 3
    s = s.replace(anchor,anchor+'\n    switches = state["switches"][0]')
    return s

def speed(s):
    # Use the attack vector already built by the NN for this exact position.
    early = """    if THREATHIST:
        thr = threat_map(st, side)
        ss[row, SS_THR] = thr"""
    s = replace(s, early, early.replace('if THREATHIST:', 'if THREATHIST and not (switches & 1):'))
    anchor = '    prev_pt = ss[row - 1, SS_PT] if ply >= 1 else -1'
    s = replace(s, anchor, """    if switches & 1:
        if acc[ply, 0, w1.shape[1]] and acc[ply, 1, w1.shape[1]]:
            thr = np.int64(sets(acc, ply)[8 + (side ^ 1)])
        else:
            thr = threat_map(st, side)
        ss[row, SS_THR] = thr
""" + anchor)
    # Stage noisy moves and the generated TT move. Mark all other quiets.
    s = replace(s,'    k1 = killers[ply, 0]',"""    pending = tt_move < 0
    if pending:
        tt_move = -1 - tt_move
    k1 = killers[ply, 0]""")
    s = replace(s,'        else:\n            pt = p * 120 + to\n            s = history',
                   '        elif pending:\n            s = 5000000\n        else:\n            pt = p * 120 + to\n            s = history')
    s = replace(s,'        tt_move,\n        killers,','        (-1 - tt_move) if switches & 2 else tt_move,\n        killers,')
    anchor = '        move_score = sc[i]\n        sc[i] = SC_SKIPPED'
    s = replace(s,anchor,"""        if switches & 2 and sc[i] == 5000000:
            # A TT or noisy move may have changed history since generation.
            # Keep already demoted captures and the searched prefix intact.
            if not is_root and legal > 0 and best > -MATE_BOUND and depth <= 8 and legal >= lmp_limit:
                end = i
                for j in range(i, n):
                    if sc[j] != 5000000:
                        mv[end] = mv[j]
                        sc[end] = sc[j]
                        end += 1
                n = end
                if i == n:
                    break
            else:
                for j in range(i, n):
                    if sc[j] == 5000000:
                        pm = mv[j]
                        f = pm & M_FROM
                        t = (pm & M_TO) >> 7
                        dest = bd[f] * 120 + t
                        value = history[hist_row(side, thr, f, t), f * 120 + t]
                        value += cont[max(0, prev_pt), dest] + cont[max(0, prev2_pt), dest]
                        value += pawnhist[ph, dest]
                        if pm == killers[ply, 1]:
                            value = SC_KILLER2
                        if pm == killers[ply, 0]:
                            value = SC_KILLER1
                        sc[j] = value
            m = pick_next(bd, mv, sc, n, i, st)
""" + anchor)
    return s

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
