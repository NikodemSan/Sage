from pathlib import Path
import json,hashlib,subprocess,random,shutil
R=Path(__file__).resolve().parent
P=R.parent/'net4-width512-regions11'
A=R/'engine'
B=R/'control'
pin='5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(P/'sample.json')=='2574c69a80365885202b0014fae34f6c0059d48cec56d8743146e5b9b0ca59ba'
assert sha(P/'k8/weights.npz')=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
for f in (P/'k8').glob('*.py'):
    assert f.read_bytes()==subprocess.check_output(['git','-C',str(R.parent/'sage-public-research'),'show',pin+':sage_epyc/'+f.name])
cases=json.loads((P/'sample.json').read_bytes())['cases']
past=json.loads((P/'roots.json').read_bytes())
assert len(set(c['game'] for c in cases))==120
assert set(r['fen'] for r in past)=={p['fen'] for g in cases for p in g['picks'] if p['fen'] in {r['fen'] for r in past}}
roots=[]
for c in cases:
    if any(c['history'][:len(r['moves'])]==r['moves'] for r in past):continue
    j=len(roots)
    p=c['picks'][j%6]
    roots.append(dict(i=j,game=c['game'],eco=c['eco'],fen=p['fen'],moves=c['history'][:p['ply']]))
assert len(roots)==72
(R/'roots.json').write_text(json.dumps(roots,indent=1))
shutil.copytree(P/'k8',B,ignore=shutil.ignore_patterns('__pycache__'))
def edit(d,f,reps):
    p=d/f
    s=p.read_text(encoding='utf8')
    for a,b in reps:
        assert s.count(a)==1,a
        s=s.replace(a,b)
    p.write_text(s,encoding='utf8',newline='\n')
edit(B,'zsearch.py',[('SI_SIZE = 12','SI_SIZE = 13'),('    sinfo[SI_CHECK] += 1','''    if sinfo[SI_NODES] >= 163840:
        sinfo[SI_STOP] = 1
        return
    sinfo[SI_CHECK] += 1''')])
shutil.copytree(B,A)
edit(A,'zengine.py',[('        self.sinfo[zs.SI_GEN] = generation','''        self.sinfo[zs.SI_GEN] = generation
        self.sinfo[16:23] = self.event''')])
a='        stand = corrected(corr, side, pawn_key(bd), raw)'
edit(A,'zsearch.py',[
('SI_SIZE = 13','SI_SIZE = 512 + 20000 * 44'),
('    ply = st[ST_PLY]\n    if CORRECTIONS and common_dead_material(bd, acc, ply, w1):\n        return 0\n    hl =','''    ply = st[ST_PLY]
    sinfo[256+ply] = 0
    if CORRECTIONS and common_dead_material(bd, acc, ply, w1):
        return 0
    hl ='''),
('    if depth <= 0:\n        return qsearch(','''    if depth <= 0:
        sinfo[13] = sinfo[SI_NODES]+1
        return qsearch('''),
('            make_null(bd, st, undo, hs)','            sinfo[128+ply] = 0\n            make_null(bd, st, undo, hs)'),
('        ss[row, SS_PT] = pt','        ss[row, SS_PT] = pt\n        sinfo[128+ply] = m'),
(a,a+'''
        if not tt_hit and sinfo[13] == sinfo[SI_NODES] and 0 < ply <= 32 and beta == alpha+1:
            if sinfo[16] == sinfo[SI_NODES]:
                if key == sinfo[17] and stand == sinfo[18] and beta == sinfo[19] and ply == sinfo[20] and raw == sinfo[21]:
                    sinfo[23] += 1
                    stand = sinfo[22]
            if sinfo[16] == -1 and 32768 <= sinfo[SI_NODES] <= 155648 and abs(beta) <= 250 and -25 <= stand-beta <= 24:
                eligible = True
                for ti in range(ply):
                    if sinfo[128+ti] == 0:
                        eligible = False
                        break
                if eligible:
                    tn = gen_moves(bd, st, mv, True)
                    for ti in range(tn):
                        tm = mv[ti]
                        if (tm & M_PROMO) or not (tm & F_CAPTURE) or see_ge(bd, tm, 0, sbuf):
                            eligible = False
                            break
                if eligible:
                    off = 512 + sinfo[12]*44
                    sinfo[12] += 1
                    if off+44 <= len(sinfo):
                        sinfo[256+ply] = off
                        sinfo[off] = sinfo[SI_NODES]
                        sinfo[off+1] = key
                        sinfo[off+2] = stand
                        sinfo[off+3] = beta
                        sinfo[off+4] = ply
                        sinfo[off+5] = raw
                        for ti in range(ply):
                            sinfo[off+12+ti] = sinfo[128+ti]'''),
('    alpha_orig = alpha\n    legal = 0','    alpha_orig = alpha\n    trace_best = 0\n    legal = 0'),
('            best = score\n            if score > alpha:\n                best_move = m\n                alpha = score\n                if is_root:', '''            best = score
            trace_best = sinfo[257+ply]
            if score > alpha:
                best_move = m
                alpha = score
                if is_root:'''),
('            corr_update(corr, side, pkey, best - raw, depth)\n    return best','''            corr_update(corr, side, pkey, best - raw, depth)
    sinfo[256+ply] = trace_best
    if trace_best > 0:
        sinfo[trace_best+6] += 1
    return best''')])
print(len(roots))

edit(A,'zsearch.py',[('                    mode, tbl_mg, tbl_eg, acc, w1, w2, b2, no, a_cut)','                    mode, tbl_mg, tbl_eg, acc, w1, w2, b2, no, a_cut)\n        sinfo[256+ply] = 0')])
