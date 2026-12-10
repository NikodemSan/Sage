"""Materialise exact comparison variants in a new scratch directory."""

import argparse
from io import BytesIO
from pathlib import Path
import subprocess
from zipfile import ZipFile

BASE = "5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38"
CHECKPOINT = "685eb777d57cc6eb152823a519e67742d19dbba2"


def one(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new, 1)


def instrument(source):
    # Profiling only. Keep timing separate from counters.
    source = one(source, "SI_SIZE = 12", "SI_SIZE = 20")
    source = one(source, "def has_legal_move(bd, st, undo, hs, buf):",
                 "def has_legal_move(bd, st, undo, hs, buf, sinfo):")
    source = one(source, "int32[::1]))\ndef has_legal_move", "int32[::1], int64[::1]))\ndef has_legal_move")
    source = one(source, """                unmake_move(bd,st,undo,m)
                return True
    n = gen_moves(bd, st, buf, False)""", """                unmake_move(bd,st,undo,m)
                sinfo[18] += 1
                return True
    sinfo[19] += 1
    n = gen_moves(bd, st, buf, False)""")
    source = one(source, "def quiet_has_legal_move(bd, st, undo, hs, buf):",
                 "def quiet_has_legal_move(bd, st, undo, hs, buf, sinfo, site):\n    sinfo[site] += 1")
    source = one(source, "int32[::1]))\ndef quiet_has_legal_move",
                 "int32[::1], int64[::1], int64))\ndef quiet_has_legal_move")
    source = one(source, """                    return True
            rank += step
    return has_legal_move(bd, st, undo, hs, buf)""", """                    sinfo[15] += 1
                    return True
            rank += step
    sinfo[16] += 1
    return has_legal_move(bd, st, undo, hs, buf, sinfo)""")
    needle = "not quiet_has_legal_move(bd, st, undo, hs, mv)"
    assert source.count(needle) == 2
    source = source.replace(needle, "not quiet_has_legal_move(bd, st, undo, hs, mv, sinfo, 12)", 1)
    source = one(source, needle, "not quiet_has_legal_move(bd, st, undo, hs, mv, sinfo, 13)")
    source = one(source, "not quiet_has_legal_move(bd, st, undo, hs, mvbuf[ply])",
                 "not quiet_has_legal_move(bd, st, undo, hs, mvbuf[ply], sinfo, 14)")
    source = source.replace("not has_legal_move(bd, st, undo, hs, mvbuf[ply])",
                            "not has_legal_move(bd, st, undo, hs, mvbuf[ply], sinfo)")
    return one(source, """mode, tbl_mg, tbl_eg, acc, w1, w2, b2):
    sinfo[SI_NODES] += 1""", """mode, tbl_mg, tbl_eg, acc, w1, w2, b2):
    sinfo[17] += 1
    sinfo[SI_NODES] += 1""")


def time_guards(source):
    # Windows profiling only. Use the native counter in nopython code.
    source = one(instrument(source), "SI_SIZE = 20", "SI_SIZE = 30")
    signature = "int32[::1], int64[::1], int64"
    marker = f"""@fixed((int8[::1], int32[::1], int32[:, ::1], int64[::1], {signature}))
def quiet_has_legal_move(bd, st, undo, hs, buf, sinfo, site):"""
    source = one(source, marker,
               """import ctypes as _profile_ctypes

_profile_qpc = _profile_ctypes.windll.kernel32.QueryPerformanceCounter
_profile_qpc.argtypes = [_profile_ctypes.POINTER(_profile_ctypes.c_int64)]
_profile_qpc.restype = _profile_ctypes.c_int32


@fixed((int64[::1],))
def profile_ticks(sinfo):
    _profile_qpc(sinfo[29:].ctypes)
    return sinfo[29]


""" + marker.replace("def quiet_has_legal_move", "def profile_legal_move"))
    return one(source, "\n\n@fixed((int8[::1], int32[:, :, ::1], int64, int16[:, ::1]))",
               "\n\n" + marker + """
    start = profile_ticks(sinfo)
    floor = profile_ticks(sinfo) - start
    pawn_proven = sinfo[15]
    start = profile_ticks(sinfo)
    found = profile_legal_move(bd, st, undo, hs, buf, sinfo, site)
    elapsed = profile_ticks(sinfo) - start
    # Slots 20-22 time proven pawns; 23-25 time complete fallbacks.
    # Slots 26-28 measure a clock-only bracket at each site. Slot 29 is scratch.
    slot = site + (8 if sinfo[15] != pawn_proven else 11)
    sinfo[slot] += elapsed
    sinfo[site + 14] += floor
    sinfo[29] = 0
    return found


@fixed((int8[::1], int32[:, :, ::1], int64, int16[:, ::1]))""")


def pawn_ranks(source):
    return one(source, """        # Try ordinary pawn pushes on the first two pawn ranks. A push from
        # off a king ray cannot expose check. Unproved cases use the full test.
        for i in range(2):""", """        # Search every pawn rank for a one-square push off a king ray.
        # On the promotion rank the same empty destination permits promotion.
        for i in range(6):""")


def piece_witness(source):
    # Try the existing cheap pawns first, then inspect potential witnesses
    # behind the pawns and on advanced ranks before doing complete movegen.
    needle = "            rank += step\n    return has_legal_move(bd, st, undo, hs, buf)"
    return one(source, needle, """            rank += step
        for s in range(64):
            fr = SQ120[s if side == WHITE else 63 - s]
            p = bd[fr]
            if p < pawn or p >= pawn + 5 or KING_RAY_DELTAS[abs(fr - king)]:
                continue
            typ = p - pawn + 1
            if typ == 1:
                if bd[fr + step] == EMPTY:
                    return True
                continue
            for j in range(8):
                if (typ == 3 and j in (1, 3, 4, 6)) or (typ == 4 and j in (0, 2, 5, 7)):
                    continue
                to = fr + (N_OFF[j] if typ == 2 else K_OFF[j])
                victim = bd[to]
                if victim == EMPTY or (victim > EMPTY and PIECE_COLOR[victim] != side
                                       and victim != WK and victim != BK):
                    return True
    return has_legal_move(bd, st, undo, hs, buf)""")


def inline_witness(source):
    return one(source, "int32[::1]))\ndef quiet_has_legal_move",
               'int32[::1]), inline="always")\ndef quiet_has_legal_move')



def late_check(source):
    # Restore baseline ordering and keep exact mate/stalemate on exceptional exits.
    source = one(source, """    side = st[ST_SIDE]
    ksq = st[ST_KSQ_W] if side == WHITE else st[ST_KSQ_B]
    incheck = attacked(bd, ksq, side ^ 1)
    if not is_root:
        if st[ST_HALF] >= 100 or is_repetition(hs, hl, ply, st[ST_HALF]):
            if incheck and not has_legal_move(bd, st, undo, hs, mvbuf[ply]):
                return -MATE + ply
            return 0
        if ply >= 120:
            if not has_legal_move(bd, st, undo, hs, mvbuf[ply]):
                return -MATE + ply if incheck else 0
            return evaluate(bd, st, mode, tbl_mg, tbl_eg, acc, ply, w1, w2, b2)""", """    side = st[ST_SIDE]
    if not is_root:
        if st[ST_HALF] >= 100 or is_repetition(hs, hl, ply, st[ST_HALF]):
            ksq = st[ST_KSQ_W] if side == WHITE else st[ST_KSQ_B]
            if attacked(bd, ksq, side ^ 1) and not has_legal_move(bd, st, undo, hs, mvbuf[ply]):
                return -MATE + ply
            return 0
        if ply >= 120:
            if not has_legal_move(bd, st, undo, hs, mvbuf[ply]):
                ksq = st[ST_KSQ_W] if side == WHITE else st[ST_KSQ_B]
                return -MATE + ply if attacked(bd, ksq, side ^ 1) else 0
            return evaluate(bd, st, mode, tbl_mg, tbl_eg, acc, ply, w1, w2, b2)""")
    return one(source, """    if incheck:
        depth += 1
    # Runtime booleans""", """    ksq = st[ST_KSQ_W] if side == WHITE else st[ST_KSQ_B]
    incheck = attacked(bd, ksq, side ^ 1)
    if incheck:
        depth += 1
    # Runtime booleans""")


def extract(commit, dest):
    archive = subprocess.check_output(["git", "archive", "--format=zip", commit, "sage_epyc"])
    with ZipFile(BytesIO(archive)) as z:
        for name in z.namelist():
            path = Path(name)
            assert path.parts[0] == "sage_epyc" and not path.is_absolute() and ".." not in path.parts
            target = dest / path
            if not name.endswith("/"):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(name))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scratch", type=Path)
    args = parser.parse_args()
    args.scratch.mkdir(parents=True)
    extract(BASE, args.scratch / "base")
    extract(CHECKPOINT, args.scratch / "checkpoint")
    variants = (
        ("profile", instrument),
        ("profile-time", time_guards),
        ("pawn-ranks", pawn_ranks),
        ("piece-witness", piece_witness),
        ("inline", inline_witness),
        ("late-check", late_check),
    )
    for name, transform in variants:
        extract(CHECKPOINT, args.scratch / name)
        zsearch = args.scratch / name / "sage_epyc" / "zsearch.py"
        zsearch.write_text(transform(zsearch.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
