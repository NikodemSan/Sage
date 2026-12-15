from pathlib import Path
import hashlib
import json

root = Path(__file__).resolve().parent
prior = root.parent / "net4-incremental-pawn-key"
plan = json.loads((prior / "plan.json").read_bytes())
sources = plan["engines"]["candidate"]
for name, expected in sources.items():
    data = (prior / "engines" / "candidate" / name).read_bytes()
    assert hashlib.sha256(data).hexdigest() == expected, name
    for arm in ("pin", "candidate"):
        (root / "engines" / arm / name).write_bytes(data)

target = root / "engines" / "candidate" / "zboard.py"
source = target.read_bytes().decode("utf-8")
newline = "\r\n" if "\r\n" in source else "\n"
source = source.replace("\r\n", "\n")

def change(old, new):
    global source
    assert source.count(old) == 1, old
    source = source.replace(old, new)

change("from numba import boolean, int8, int16, int32, int64, float64, njit  # noqa: E402",
       """from llvmlite import ir  # noqa: E402
from numba import boolean, int8, int16, int32, int64, float64, njit  # noqa: E402
from numba.extending import intrinsic  # noqa: E402""")
change("ST_PAWN_KEY = 8", """ST_PAWN_KEY = 8
ST_OCCUPANCY = 9  # Two consecutive 32-bit words per colour.""")
change("""for _s in range(64):
    SQ64[SQ120[_s]] = _s

N_OFF""", """OCC_WORD = np.zeros(120, dtype=np.int32)
OCC_BIT = np.zeros(120, dtype=np.int32)
for _s in range(64):
    _sq = SQ120[_s]
    SQ64[_sq] = _s
    OCC_WORD[_sq] = _s >> 5
    OCC_BIT[_sq] = np.uint32(1 << (_s & 31)).view(np.int32)

CASTLE_OCC_XOR = np.zeros(120, dtype=np.int32)
for _king, _rook_from, _rook_to in ((27, 28, 26), (23, 21, 24), (97, 98, 96), (93, 91, 94)):
    CASTLE_OCC_XOR[_king] = OCC_BIT[_rook_from] ^ OCC_BIT[_rook_to]

N_OFF""")
change("undo = np.zeros((MAX_PLY + 2, 5), dtype=np.int32)",
       "undo = np.zeros((MAX_PLY + 2, 9), dtype=np.int32)")
change("""    pawn_key = 0
    for s in range(64):""", """    pawn_key = 0
    st[ST_OCCUPANCY:ST_OCCUPANCY + 4] = 0
    for s in range(64):""")
change("""                bd[square] = p
                if p == WP or p == BP:""", """                bd[square] = p
                st[ST_OCCUPANCY + 2 * int(p >= BP) + OCC_WORD[square]] |= OCC_BIT[square]
                if p == WP or p == BP:""")
change("""@fixed((int8[::1], int32[::1], int32[::1], boolean))
def gen_moves""", """@intrinsic
def lowest_set_bit(typing_context, mask):
    signature = int32(mask)

    def emit(context, builder, signature, arguments):
        (value,) = arguments
        flag = ir.IntType(1)
        function_type = ir.FunctionType(value.type, [value.type, flag])
        intrinsic_fn = builder.module.declare_intrinsic("llvm.cttz", [value.type], fnty=function_type)
        count = builder.call(intrinsic_fn, [value, ir.Constant(flag, 1)])
        return builder.trunc(count, ir.IntType(32))

    return signature, emit


@fixed((int8[::1], int32[::1], int32[::1], boolean))
def gen_moves""")
change("""        lo = 1
        hi = 6
""", """        lo = 1
""")
change("""        lo = 7
        hi = 12
""", """        lo = 7
""")
change("""    for s in range(64):
        sq = SQ120[s]
        p = bd[sq]
        if p < lo or p > hi:
            continue
        pt = p - lo + 1""", """    base = ST_OCCUPANCY + 2 * side
    pieces = np.uint64(np.uint32(st[base])) | (np.uint64(np.uint32(st[base + 1])) << np.uint64(32))
    while pieces != 0:
        sq = SQ120[lowest_set_bit(pieces)]
        pieces &= pieces - np.uint64(1)
        pt = bd[sq] - lo + 1""")
change("""    st[ST_PAWN_KEY] = undo[ply, 4]

    p = bd[to]""", """    st[ST_PAWN_KEY] = undo[ply, 4]
    for word in range(4):
        st[ST_OCCUPANCY + word] = undo[ply, 5 + word]

    p = bd[to]""")
change("""    undo[ply, 4] = pawn_key

    h ^= Z_CASTLE""", """    undo[ply, 4] = pawn_key
    for word in range(4):
        undo[ply, 5 + word] = st[ST_OCCUPANCY + word]
    ours = ST_OCCUPANCY + 2 * side
    theirs = ST_OCCUPANCY + 2 * (side ^ 1)
    st[ours + OCC_WORD[fr]] ^= OCC_BIT[fr]
    st[ours + OCC_WORD[to]] ^= OCC_BIT[to]

    h ^= Z_CASTLE""")
change("""        bd[csq] = EMPTY
        undo[ply, 0] = BP if side == WHITE else WP
    elif cap != EMPTY:
        captured_key = Z_PIECE[cap, to]""", """        bd[csq] = EMPTY
        st[theirs + OCC_WORD[csq]] ^= OCC_BIT[csq]
        undo[ply, 0] = BP if side == WHITE else WP
    elif cap != EMPTY:
        st[theirs + OCC_WORD[to]] ^= OCC_BIT[to]
        captured_key = Z_PIECE[cap, to]""")
change("""    if m & F_CASTLE:
        if to == 27:
            bd[28] = EMPTY""", """    if m & F_CASTLE:
        st[ours + OCC_WORD[to]] ^= CASTLE_OCC_XOR[to]
        if to == 27:
            bd[28] = EMPTY""")
target.write_bytes(source.replace("\n", newline).encode("utf-8"))
plan["engines"] = {
    "pin": sources,
    "candidate": {**sources, "zboard.py": hashlib.sha256(target.read_bytes()).hexdigest()},
}
plan["reference"] = "Incremental pawn-key candidate, additive occupancy-only probe"
plan["undo_bytes"] = {"pin": 130 * 5 * 4, "candidate": 130 * 9 * 4}
plan["gate"] = ("Exact ordered full and capture-only generation and exact fixed-depth iterations. "
                "Require at least 2% median lower wall time overall and in the routine group, "
                "with lower median wall time in each repeat. Keep failure evidence locally.")
(root / "plan.json").write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
