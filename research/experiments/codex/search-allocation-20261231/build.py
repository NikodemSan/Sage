"""Generate isolated probe code from stock 6.5, never patch the player in place."""
import hashlib, json, os, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BUILD = HERE / "build"
PIN = "d34db4242a8ce649dfae7dc8aaded3ab05bfd961"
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

GATE = """4 <= depth <= 8 and is_quiet and red > 0 and not pv_node and not incheck and not gives_check and ext == 0 and excluded == 0 and abs(alpha) < MATE_BOUND"""
# Only the selected outer move may change the probe's scratch row.
START = """
        probing = False
        probe = state["probe"]
        if probe[0] and not probe[1] and (GATE):
            seed = (probe[2] * 48271) % 2147483647
            probe[2] = seed
            if seed < 536870912:
                probing = True
                probe[1] = 1
                probe[3] += 1
                rx = (probe[3] - 1) % 65536
                log = state["samples"]
                log[rx, 0] = depth
                log[rx, 1] = red
                log[rx, 2] = min(255, legal)
                log[rx, 3] = hscore
                log[rx, 4] = alpha - static_eval
                log[rx, 5] = corr_abs
                log[rx, 6] = int(improving) + 2*int(cut_node) + 4*int(tt_noisy) + 8*int(tt_pv)
                log[rx, 7] = int(move_score >= SC_COUNTER)
                arm = seed % 3 - 1
                log[rx, 8] = arm
                red = max(0, min(new_depth - 1, red + arm))
                log[rx, 9] = red
                log[rx, 10] = 0
                log[rx, 11] = -1 if red > 0 else 0
                log[rx, 13] = -1
                log[rx, 14] = ply
                log[rx, 15] = m
""".replace("GATE", GATE)

AFTER = """
            if probing:
                if stage == 0:
                    log[rx, 10] = score - alpha
                    log[rx, 11] = sinfo[SI_NODES] - root_n0
                    if score <= alpha and not sinfo[SI_STOP]:
                        stage = 1
                        continue
                else:
                    log[rx, 12] = score - alpha
                    log[rx, 13] = sinfo[SI_NODES] - root_n0 - log[rx, 11]
                    probe[1] = 0
"""
def generate():
    assert sha(ROOT / "weights.npz") == NET
    BUILD.mkdir(exist_ok=True)
    s = (ROOT / "zsearch.py").read_text(encoding="utf8")
    anchor = '        ("rootn", np.int64, (120 * 120 if ROOTORD else 8,)),'
    s = replace(s, anchor, anchor + '\n        ("probe", np.int64, (4,)),\n        ("samples", np.int32, (65536, 16)),')
    for anchor, insert in [('        # PVS with LMR.', START), ('            if POSTLMR and stage == 1', AFTER)]:
        s = replace(s, anchor, insert + anchor)
    (BUILD / "zsearch.py").write_text(s, encoding="utf8", newline="\n")
    (BUILD / "params.json").write_bytes((ROOT / "params.json").read_bytes())

def verify(agent):
    import check_sage65 as check
    import zsearch
    assert Path(zsearch.__file__).parent == BUILD and check.settings_match()
    assert agent.WEIGHTS == NET and agent.ENGINE.tt.nbytes == 128 << 20
    got = json.loads(json.dumps(list(check.traces(agent))))
    want = json.loads((HERE/"stock.json").read_bytes())["fixtures"]
    assert len(got) == len(want) == 24
    for a,b in zip(got, want):
        if a != b:
            raise RuntimeError((a,b))
    print("Verified stock on 24 histories", sum(r["nodes"] for r in got), flush=True)
