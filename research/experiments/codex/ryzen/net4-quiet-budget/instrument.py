"""Generate diagnostic copies from the previously verified signed-hash replay."""
from window import *
import shutil
OLD=ROOT.parent/'net4-defence-holdout-signed'
EXTRA='ALT TOTAL_LMP DISPLACED FIRST_QUIET SURVIVE FIRST_SURVIVE ADMITTED RAISED CUTOFF REPLY_LMP REPLY_DISPLACED REPLY_SURVIVE REPLY_PRIOR_CAP REPLY_FAILLOW REPLY_MARGIN ALT_DEPTH ALT_RANK ALT_RED ALT_FULL ALT_FAILLOW ALT_MARGIN ALT_PRIOR_CAP'.split()
def replace(t,a,b):
    assert t.count(a)==1,a
    return t.replace(a,b)
def build(arm,prior):
    target=ROOT/'engines'/arm
    target.mkdir(parents=True)
    for name,digest in prior['packages'][arm]['diagnostics'].items():
        src=OLD/'engines'/arm/name
        assert sha(src)==digest
        shutil.copyfile(src,target/name)
    z=target/'zsearch.py'
    t=z.read_text(encoding='utf-8')
    assert 'and key == sinfo[SI_W_KEY]' in t
    t=replace(t,'SI_SIZE = 43',', '.join('SI_W_'+k for k in EXTRA)+f' = range(43, {43+len(EXTRA)})\nSI_SIZE = {43+len(EXTRA)}')
    t=replace(t,'    lmp_limit = (LMP_BASE','    quiet_legal = 0\n    prior_caps = 0\n    lmp_limit = (LMP_BASE')
    t=replace(t,'        # move-count, futility','        displaced = False\n        # move-count, futility')
    t=replace(t,'''                if depth <= 8 and legal >= lmp_limit:
                    continue''','''                if depth <= 8 and legal >= lmp_limit:
                    sinfo[SI_W_TOTAL_LMP] += 1
                    if watch_move:
                        sinfo[SI_W_REPLY_LMP] += 1
                    if quiet_legal >= lmp_limit:
                        continue
                    displaced = True
                    sinfo[SI_W_DISPLACED] += 1
                    if quiet_legal == 0:
                        sinfo[SI_W_FIRST_QUIET] += 1
                    if watch_move:
                        sinfo[SI_W_REPLY_DISPLACED] += 1''')
    t=replace(t,'''            elif depth <= 8 and move_score < SC_GOOD_CAP''','''                if displaced:
                    sinfo[SI_W_SURVIVE] += 1
                    if quiet_legal == 0:
                        sinfo[SI_W_FIRST_SURVIVE] += 1
                    if watch_move:
                        sinfo[SI_W_REPLY_SURVIVE] += 1
                    if sinfo[SI_W_PROMOTE] != 4:
                        continue
            elif depth <= 8 and move_score < SC_GOOD_CAP''')
    t=replace(t,'''        legal += 1
        sc[i] = SC_TRIED''','''        legal += 1
        if is_quiet:
            quiet_legal += 1
        if displaced:
            sinfo[SI_W_ADMITTED] += 1
        sc[i] = SC_TRIED''')
    t=replace(t,'''        if watch_move and depth >= sinfo[SI_W_PICK_DEPTH]:''','''        alternate = is_root and m == sinfo[SI_W_ALT]
        if alternate and depth >= sinfo[SI_W_ALT_DEPTH]:
            sinfo[SI_W_ALT_DEPTH] = depth
            sinfo[SI_W_ALT_RED] = red
            sinfo[SI_W_ALT_RANK] = legal
            sinfo[SI_W_ALT_PRIOR_CAP] = prior_caps
        if alternate and sinfo[SI_W_PROMOTE] == 5:
            red = 0
        if watch_move and depth >= sinfo[SI_W_PICK_DEPTH]:
            sinfo[SI_W_REPLY_PRIOR_CAP] = prior_caps''')
    t=replace(t,'        # PVS with LMR. Stage 0:', '''        if is_capture:
            prior_caps += 1
        # PVS with LMR. Stage 0:''')
    t=replace(t,'''            if watch_move:
                sinfo[SI_W_RESULT] = score''','''            if not sinfo[SI_STOP]:
                if alternate and stage != 0:
                    sinfo[SI_W_ALT_FULL] = max(sinfo[SI_W_ALT_FULL], c_depth)
                if stage == 0 and score <= alpha:
                    if alternate:
                        sinfo[SI_W_ALT_FAILLOW] += 1
                        sinfo[SI_W_ALT_MARGIN] = alpha - score
                    if watch_move:
                        sinfo[SI_W_REPLY_FAILLOW] += 1
                        sinfo[SI_W_REPLY_MARGIN] = alpha - score
            if watch_move:
                sinfo[SI_W_RESULT] = score''')
    t=replace(t,'''        if score > best:
            best = score
            if score > alpha:
                best_move = m
                alpha = score
                if is_root:''','''        if displaced and score > alpha:
            sinfo[SI_W_RAISED] += 1
            if score >= beta:
                sinfo[SI_W_CUTOFF] += 1
        if score > best:
            best = score
            if score > alpha:
                best_move = m
                alpha = score
                if is_root:''')
    z.write_text(t,encoding='utf8',newline='\n')
    z=target/'zengine.py'
    t=replace(z.read_text(encoding='utf-8'),'self.sinfo[zs.SI_W_PROMOTE] = watch','self.sinfo[zs.SI_W_PROMOTE] = watch[:3]\n        self.sinfo[zs.SI_W_ALT] = watch[3] if len(watch) > 3 else 0')
    z.write_text(t,encoding='utf8',newline='\n')
    return {n:sha(target/n) for n in prior['packages'][arm]['diagnostics']}

def generate():
    old=read(OLD/'replay-plan.json')
    code=(OLD/'frozen_history.py').read_text(encoding='utf-8-sig')
    code=code[code.index('def run_case('):]
    code=code[:code.index('    baseline, depth, exact = matched')]+'''    alternate = encode(board,preferred)[1]
    watch = (*watch,alternate)
    baseline, depth, exact = matched(board, logged, watch)
    variants = {}
    for name,policy in [('quiet_count',4),('reply_full',2),('alternate_full',5)]:
        if policy == 2 and not reply:continue
        if policy == 5 and preferred == played:continue
        restore(state)
        variants[name] = search(board,cap+1 if depth == logged['depth'] else cap,depth,watch=(*watch[:2],policy,alternate))
    return dict(id=index,reply=reply,prime=prime,ordinary=baseline,archive_exact=exact,analyses=variants)
'''
    code='from window import chess\nWATCH='+repr(tuple(old['watch_order']+EXTRA))+'\n'+code
    compile(code,'history.py','exec')
    (ROOT/'history.py').open('x',encoding='utf8',newline='').write(code)
    sources={arm:build(arm,old) for arm in ('pin','faster','pawn-key')}
    write(ROOT/'build.json',dict(sources=sources,previous=sha(OLD/'replay-plan.json'),state=old['state'],
        generator=sha(Path(__file__)),history=sha(ROOT/'history.py')))
if __name__=='__main__':generate()

