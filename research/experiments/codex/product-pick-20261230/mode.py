"""Derive main-search move pickers from compact T13. Keep quiescence scalar."""
import importlib.util

BANDS='''# Each band fits 24 signed bits including victim, promotion and history.
# These priorities preserve every comparison. A pawn capture with adverse
# history can still be slightly below SC_GOOD_CAP, but above all killers.
SC_TT = 8_000_000
SC_GOOD_CAP = 4_000_000
SC_KILLER1 = 3_000_000
SC_KILLER2 = 2_900_000
SC_COUNTER = 2_800_000
SC_BAD_CAP = -4_000_000
SC_UNDERPROMO = -6_500_000
'''

VECTOR='''from llvmlite import ir
from numba import types
from numba.extending import intrinsic
from zpaired import AVX2


@intrinsic
def _largest_eight_lanes(ctx, scores, first, end):
    """Maximum of at least eight contiguous scores, including their tie bits."""
    if scores.dtype != types.int32 or scores.ndim != 1 or scores.layout != 'C':
        raise TypeError('expected dense int32 scores')
    if first != types.int64 or end != types.int64:
        raise TypeError('expected signed 64-bit offsets')
    sig = types.int32(scores, first, end)

    def emit(context, b, signature, values):
        i32, i64 = ir.IntType(32), ir.IntType(64)
        lanes = ir.VectorType(i32, 8)
        ptr = context.make_array(signature.args[0])(context, b, value=values[0]).data

        def load(i):
            return b.load(b.bitcast(b.gep(ptr, [i]), lanes.as_pointer()), align=4)

        def larger(x, y):
            return b.select(b.icmp_signed('>', x, y), x, y)

        # The last full vector can overlap the preceding one. Neither crosses
        # the active suffix. This avoids a separate scalar remainder.
        last = b.sub(values[2], i64(8))
        initial = larger(load(values[1]), load(last))
        start = b.add(values[1], i64(8))
        before = b.block
        loop = b.append_basic_block('scan_scores')
        done = b.append_basic_block('reduce_scores')
        b.cbranch(b.icmp_signed('<', start, last), loop, done)
        b.position_at_end(loop)
        index = b.phi(i64)
        peak = b.phi(lanes)
        index.add_incoming(start, before)
        peak.add_incoming(initial, before)
        updated = larger(peak, load(index))
        nxt = b.add(index, i64(8))
        index.add_incoming(nxt, loop)
        peak.add_incoming(updated, loop)
        b.cbranch(b.icmp_signed('<', nxt, last), loop, done)
        b.position_at_end(done)
        result = b.phi(lanes)
        result.add_incoming(initial, before)
        result.add_incoming(updated, loop)
        for step in (4, 2, 1):
            mask = ir.Constant(lanes, [j ^ step for j in range(8)])
            result = larger(result, b.shuffle_vector(result, result, mask))
        return b.extract_element(result, i32(0))

    return sig, emit


@njit(inline='always')
def rank_key(score, slot):
    # The original picker takes the earliest CURRENT slot in a tie.
    return (score << 8) | (255 - slot)


'''

PICK='''    """Pick a move by signed priority then by the earliest current slot."""
    while True:
        if AVX2 and n - i >= 8:
            peak = _largest_eight_lanes(sc, i, n)
        else:
            peak = sc[i]
            for j in range(i + 1, n):
                if sc[j] > peak:
                    peak = sc[j]
        best = 255 - (peak & 255)
        bs = peak >> 8
        if best != i:
            tmp = mv[i]
            mv[i] = mv[best]
            mv[best] = tmp
            sc[best] = rank_key(sc[i] >> 8, best)
        sc[i] = bs
'''

def replace(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new)

def search(s,mode):
    ranked=mode in ('rank','joint')
    tail=mode in ('tail','joint')
    if ranked:
        s=s[:s.index('SC_TT =')]+BANDS+s[s.index('SC_TRIED ='):]
    i=s.rindex('@fixed(',0,s.index('def score_moves('))
    j=s.rindex('@fixed(',0,s.index('def pick_next('))
    k=s.rindex('@fixed(',0,s.index('def is_repetition('))
    scoring=s[i:j]
    picker=s[j:k]
    pick=replace(picker,'def pick_next(','def pick_main(')
    if tail:
        scoring=replace(scoring,'    for i in range(n):','''    # Mark rare exceptions to quiets being last. A hash promotion is
    # always picked first and need not keep the tail alive.
    tail = False
    for i in range(n):''')
        scoring=replace(scoring,'            if promo:\n','            if promo:\n                tail = True\n')
        scoring=replace(scoring,'        elif promo:\n','        elif promo:\n            tail = True\n')
        scoring=scoring.rstrip()+'\n    return tail\n\n\n'
    if ranked:
        lines=[]
        for line in scoring.splitlines():
            if 'sc[i] = ' in line:
                p,v=line.split('sc[i] = ')
                line=p+'sc[i] = rank_key('+v+', i)'
            lines.append(line)
        scoring=VECTOR+'\n'.join(lines)+'\n'
        pick=pick[:pick.index('    """')]+PICK+pick[pick.index('        m = mv[i]'):]
        pick=replace(pick,'sc[i] = SC_BAD_CAP + PIECE_VAL[vic] * 100',
                     'sc[i] = rank_key(SC_BAD_CAP + PIECE_VAL[vic] * 100, i)')
    if tail:
        pick=replace(pick,'    while True:\n','    demoted = False\n    while True:\n')
        pick=replace(pick,'                continue','                demoted = True\n                continue')
        pick=replace(pick,'        return m\n','        return m, demoted\n')
    s=s[:i]+scoring+picker+pick+s[k:]
    a=s.index('def negamax(')
    head,s=s[:a],s[a:]
    call='        m = pick_next(bd, mv, sc, n, i, sbuf)'
    if tail:
        s=replace(s,'    score_moves(bd,','    tail = score_moves(bd,')
        s=replace(s,call,'''        m, demoted = pick_main(bd, mv, sc, n, i, sbuf)
        tail = tail or demoted''')
        start=s.index('                if depth <= 8 and legal >= lmp_limit:')
        end=s.index('                if lmr_d <= 4',start)
        s=s[:start]+'''                # After at least one legal move the hash move cannot
                # remain. Every ordinary capture ranks above this quiet
                # unless SEE already demoted it. Without such a demotion
                # or promotion the rest are quiet too. With no new search
                # legal, best, alpha and lmr_d cannot change again.
                if ((depth <= 8 and legal >= lmp_limit) or
                        (not incheck and lmr_d <= 8 and static_eval + FUT_BASE + FUT_MULT * lmr_d <= alpha)):
                    if not tail:
                        break
                    continue
'''+s[end:]
    else:
        s=replace(s,call,call.replace('pick_next','pick_main'))
    return head+s

def module(path):
    spec=importlib.util.spec_from_file_location(path.parent.name,path)
    obj=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj

def tune(tag,name,data,work,start):
    mode=tag.removeprefix('late-')
    if tag.startswith('late-'):
        data=module(work).tune(name,data,'late')
    if name=='zsearch.py' and mode!='core':
        s=data.decode('utf8').replace('\r\n','\n')
        data=search(s,mode).encode('utf8')
    if tag.startswith('late-') and name in ('zboard.py','zsearch.py','zeval.py'):
        data=module(start).tune(name,data,'both')
    compile(data,name,'exec')
    return data
