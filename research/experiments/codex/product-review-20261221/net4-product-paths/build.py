"""Construct an isolated, locked trace of the historical, node-stopped engine."""
from pathlib import Path
import ast,json,hashlib,sys
P=Path(__file__).resolve().parent
D=P.parent
A=D/'net4-product-decisions'
E=P/'observer'
pins={'replay-lock.json':'628e2432596cf740eec3e1aec1fa26030a882a3e07c34e3b9f0bd8b28e4afa06',
      'modules.json':'75bd22bbd325c0e055dc32d9edad41f39ede68bd6ebd02281d9ee12e6252e05f',
      'replay-files.json':'4f0fdda0a16fbc2ad34710b7d4b1a0708135676bd725fed908c7a9f172f6e4f9',
      'counterfactual.py':'cc83c9a89a80b43d5a7342f5aaeb75b5792909ef81584202ac2492e243b1522a',
      'survey2.py':'d87c3f93d9bcca82a564f3ce4ea9410954214a94824228635a0b60a45c91061b',
      'inventory.py':'653729722d460163490f61ec301988babc6769b2edb037a9b9036824ae1b53d8',
      'games.json':'e61fad8998196cba55513ae35c384c02998bc9b06ef84a1bb2890b6c48e3e59b',
      'extended.json':'4f3c9f0edbae80160fe01b3e1d9c301d3115f823b8933abe2e2664f14eca19fb'}
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def bind(p,data):
    if not isinstance(data,bytes):
        data=(json.dumps(data,sort_keys=True,allow_nan=False,indent=1)+'\n').encode()
    if not p.exists():
        with p.open('xb') as f:f.write(data)
    assert p.read_bytes()==data,p
def one(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
FIELDS='parent m rank i depth scoremove hist quiet alpha beta stage requested cut newdepth red ext check n0 n1 result stop exit ttmove ttscore ttdepth flag raw corrected static indepth afteriir ttext best bestscore parenttt parentcheck'.split()
assert len(FIELDS)==36
EXIT='pending ended TT RFP null verify singular qsearch draw mate distance dead nomoves'.split()
STAGE={-9:'excluded',-8:'lmp',-7:'futility',-6:'history',-5:'seequiet',-4:'seecapture',-3:'illegal',-2:'not_attempted',0:'reduced',1:'unreduced',2:'wide'}
def search(s):
    s=one(s,'SI_SIZE = 12', '''SI_SIZE = 32
# Earlier slots are untouched. Capture enabled, row count, pending root child.
@njit
def traced(s, parent, m, legal, i, depth, order, hist, quiet, alpha, beta, ttmove, incheck):
    j = 32 + 36 * s[13]
    if j + 36 > len(s):
        raise RuntimeError("trace capacity")
    s[13] += 1
    for f in range(36):
        s[j+f] = 0
    s[j] = parent
    s[j+1] = m
    s[j+2] = legal
    s[j+3] = i
    s[j+4] = depth
    s[j+5] = order
    s[j+6] = hist
    s[j+7] = quiet
    s[j+8] = alpha
    s[j+9] = beta
    s[j+10] = -2
    s[j+17] = s[SI_NODES]
    s[j+34] = ttmove
    s[j+35] = incheck
    return j''')
    a,s=s.split('def negamax(',1)
    s=one(s,'    ply = st[ST_PLY]\n','''    ply = st[ST_PLY]
    edge = 0
    if ply == 1 and sinfo[14] != 0:
        edge = sinfo[14]
        sinfo[14] = 0
    watching = (ply == 0 and sinfo[12] != 0) or edge != 0
''')
    def before(old,extra):
        nonlocal s
        s=one(s,old,extra+old)
    def exitmark(old,code):
        sp=old[:len(old)-len(old.lstrip())]
        before(old,f'{sp}if edge:\n{sp}    sinfo[edge+21] = {code}\n')
    before('    if CORRECTIONS and common_dead_material', '    if edge:\n        sinfo[edge+21] = 11\n')
    before('    hl = st[ST_HISTLEN]', '    if edge:\n        sinfo[edge+21] = 8\n')
    exitmark('                return -MATE + ply',9)
    exitmark('            return alpha\n\n    ksq',10)
    before('    if depth <= 0:\n        return qsearch','''    if edge:
        sinfo[edge+29] = depth
        sinfo[edge+21] = 7
''')
    before('    # transposition table','''    if edge:
        sinfo[edge+21] = 0
        sinfo[edge+24] = -1
''')
    before('        if not pv_node and tt_depth >= depth:', '''        if edge:
            sinfo[edge+22] = tt_move
            sinfo[edge+23] = tt_score
            sinfo[edge+24] = tt_depth
            sinfo[edge+25] = tt_flag
            sinfo[edge+26] = raw
''')
    exitmark('                return tt_score',2)
    before('    improving = False','''    if edge:
        sinfo[edge+26] = raw
        sinfo[edge+27] = ss[row, SS_EVAL]
        sinfo[edge+28] = static_eval
''')
    exitmark('            return static_eval',3)
    before('    se_ok = ','''    if edge:
        sinfo[edge+30] = depth
''')
    exitmark('                    return v\n',4)
    exitmark('                return null_score',5)
    exitmark('                return se_beta',6)
    before('    prev_pt = ','''    if edge:
        sinfo[edge+31] = tt_ext
''')
    before('        # move-count, futility', '''        mark = 0
        if watching:
            mark = traced(sinfo, edge, m, legal+1, i, depth, move_score, hscore, is_quiet, alpha, beta, tt_move, incheck)
''')
    for k,cond in enumerate(('depth <= 8 and legal >= lmp_limit:', 'not incheck and lmr_d <= 8 and static_eval + FUT_BASE + FUT_MULT * lmr_d <= alpha:', 'lmr_d <= 4 and hscore < -HIST_PRUNE * depth:', 'lmr_d <= 8 and not see_ge(bd, m, -SEE_QUIET * lmr_d * lmr_d, sbuf):','depth <= 8 and move_score < SC_GOOD_CAP and not see_ge(bd, m, -SEE_CAPTURE * depth, sbuf):','not make_move(bd, st, undo, hs, m):')):
        pad=' '*(20 if k<4 else 16 if k==4 else 12)
        s=one(s,cond+'\n'+pad+'continue',cond+'\n'+pad+'if mark:\n'+pad+'    sinfo[mark+10] = '+str(-8+k)+'\n'+pad+'continue')
    before('            score = -negamax(bd, st, undo, hs, mvbuf, scbuf, c_depth', '''            if watching:
                if mark == 0:
                    mark = traced(sinfo, edge, m, legal, i, depth, move_score, hscore, is_quiet, alpha, beta, tt_move, incheck)
                sinfo[mark+10] = stage
                sinfo[mark+11] = c_depth
                sinfo[mark+12] = c_cut
                sinfo[mark+13] = new_depth
                sinfo[mark+14] = red
                sinfo[mark+15] = ext
                sinfo[mark+16] = gives_check
                if is_root:
                    sinfo[14] = mark
''')
    before('            if sinfo[SI_STOP] or score <= alpha:', '''            if mark:
                sinfo[mark+18] = sinfo[SI_NODES]
                sinfo[mark+19] = score
                sinfo[mark+20] = sinfo[SI_STOP]
                mark = 0
''')
    before('    if legal == 0:\n        if excluded', '''    if edge:
        sinfo[edge+21] = 12 if legal == 0 else 1
        sinfo[edge+32] = best_move
        sinfo[edge+33] = best
''')
    return a+'def negamax('+s
def engine(s):
    s=one(s,'        self.sinfo[:] = 0','''        self.sinfo[:] = 0
        self.sinfo[12] = int(getattr(self,"tracing",False))
        self.passes = []''')
    s=one(s,'                search_n0 = int(self.sinfo[zs.SI_NODES])','''                search_n0 = int(self.sinfo[zs.SI_NODES])
                self.sinfo[13] = 0''')
    s=one(s,'                if self.sinfo[zs.SI_STOP]:\n                    break\n                if score <= alpha:', '''                if self.sinfo[12]:
                    assert self.sinfo[14] == 0
                    n = int(self.sinfo[13])
                    self.passes.append((dict(depth=depth,alpha=alpha,beta=beta,start=search_n0,score=int(score),
                        end=int(self.sinfo[0]),stop=int(self.sinfo[1]),best=int(self.sinfo[3]),count=n),
                        self.sinfo[32:32+36*n].reshape(-1,36).astype(np.int32)))
                if self.sinfo[zs.SI_STOP]:
                    break
                if score <= alpha:''')
    return s
def inputs():
    assert all(sha(A/f)==h for f,h in pins.items())
    files=read(A/'modules.json')['files']
    assert all(sha(A/'replay-engine'/f)==h for f,h in files.items())
    assert all(sha(A/f)==h for f,h in read(A/'replay-lock.json')['input'].items())
    return files
def main():
    E.mkdir(exist_ok=True)
    files=inputs()
    for f,h in files.items():
        data=(A/'replay-engine'/f).read_bytes()
        if f in ('zengine.py','zsearch.py'):
            s=(search if f=='zsearch.py' else engine)(data.decode().replace('\r\n','\n'))
            ast.parse(s)
            data=s.encode()
        bind(E/f,data)
    bind(P/'observer.json',dict(inputs=pins,files={f:sha(E/f) for f in files},builder=sha(P/'build.py'),fields=FIELDS,exit=EXIT,stages={str(k):v for k,v in STAGE.items()}))
    print('observer',sha(P/'observer.json'))
if __name__=='__main__':
    assert __debug__
    main()
