from pathlib import Path
import hashlib,sys,os,ctypes,json,shutil
R=Path(__file__).resolve().parent
P=R.parent/'net4-width512-regions11'
A=R/'engine'
A.mkdir(exist_ok=True)
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
files={}
for p in [*(P/'k8').glob('*.py'),P/'k8/weights.npz',P/'roots.json',P/'counter8-verified.jsonl']:
    files[p.relative_to(P).as_posix()]=sha(p)
    if p.parent.name=='k8':shutil.copyfile(p,A/p.name)
assert files['k8/weights.npz']=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
s=(A/'zsearch.py').read_text(encoding='utf8')
def patch(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
# Counters 128-255, 256-383 (quiet only), 384-511 (if quiet tried), 512-639 history,
# 640-767 cutoff counts. Prior quiet ranges at 65536, samples at 2065536.
patch('SI_SIZE = 12','SI_SIZE = 2065536 + 208 * 24000')
a='    lmp_limit = (LMP_BASE + depth * depth) // (1 if improving else 2)'
patch(a,a+'''
    pl_eligible = not pv_node and not incheck and excluded == 0 and not is_root
    pl_d = min(127, depth)
    pl_q0 = -1
    pl_h0 = -1
    pl_nq = 0
    pl_base = 1024 + 160*ply
    pl_t = sinfo[SI_NODES]
    pl_sample = pl_eligible and (pl_t % 13 == 1)
    if pl_eligible:
        sinfo[128+pl_d] += 1
        for pl_i in range(n):
            pl_m = mv[pl_i]
            if pl_m != tt_move and (pl_m & (F_CAPTURE|M_PROMO)) == 0:
                if pl_sample and pl_nq<80:
                    sinfo[pl_base+pl_nq*2] = pl_m
                    sinfo[pl_base+pl_nq*2+1] = sc[pl_i]
                pl_nq += 1
        if pl_nq>=2:
            sinfo[256+pl_d] += 1
        else:
            pl_eligible = False''')
a='        root_n0 = sinfo[SI_NODES]'
patch(a,a+'''
        if pl_eligible and is_quiet and m!=tt_move:
            if pl_q0<0:
                pl_q0 = root_n0
                sinfo[384+pl_d] += 1
            if move_score<SC_COUNTER and pl_h0<0:
                pl_h0 = root_n0
                sinfo[512+pl_d] += 1
        elif pl_q0>=0:
            pl_eligible=False''')
a='                if alpha >= beta:\n                    bonus = min(HIST_BONUS_MULT * depth - HIST_BONUS_SUB, HIST_BONUS_MAX)'
patch(a,'''                if alpha >= beta:
                    if pl_eligible and is_quiet and m!=tt_move:
                        sinfo[640+pl_d] += 1
                        if pl_q0 < root_n0:
                            pl_o = 65536 + sinfo[12]*5
                            sinfo[12] += 1
                            if pl_o<2065536:
                                sinfo[pl_o] = pl_d
                                sinfo[pl_o+1] = pl_q0
                                sinfo[pl_o+2] = pl_h0
                                sinfo[pl_o+3] = root_n0
                                sinfo[pl_o+4] = move_score
                        if pl_sample and pl_nq<=80:
                            pl_o = 2065536 + sinfo[13]*208
                            sinfo[13] += 1
                            if pl_o+208<=len(sinfo):
                                sinfo[pl_o] = pl_d
                                sinfo[pl_o+1] = pl_q0
                                sinfo[pl_o+2] = pl_h0
                                sinfo[pl_o+3] = root_n0
                                sinfo[pl_o+4] = m
                                sinfo[pl_o+5] = move_score
                                sinfo[pl_o+6] = pl_nq
                                sinfo[pl_o+7] = side
                                sinfo[pl_o+8] = pl_t
                                sinfo[pl_o+9] = key
                                pl_j = 16
                                for pl_i in range(64):
                                    pl_piece = bd[SQ120[pl_i]]
                                    if pl_piece!=EMPTY:
                                        sinfo[pl_o+pl_j] = 64*(pl_piece-1)+pl_i+1
                                        pl_j += 1
                                for pl_i in range(pl_nq*2):
                                    sinfo[pl_o+48+pl_i] = sinfo[pl_base+pl_i]
                    bonus = min(HIST_BONUS_MULT * depth - HIST_BONUS_SUB, HIST_BONUS_MAX)''')
(A/'zsearch.py').write_text(s,encoding='utf8')
files['instrumented']=sha(A/'zsearch.py')
assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),1<<2)
os.environ.update(SAGE_NUMBA_CACHE='0',NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
sys.path.insert(0,str(A))
import numpy as np,chess,numba,zengine as eng,zboard as zb
assert zb.MAX_PLY<400
roots=json.loads((P/'roots.json').read_bytes())
refs=[json.loads(x)['result'] for x in (P/'counter8-verified.jsonl').read_text().splitlines()[1:]]
assert len(roots)==len(refs)==48
(R/'source.json').write_text(json.dumps(dict(files=files,python=sys.version,numba=numba.__version__,np=np.__version__,chess=chess.__version__),indent=1))
for i,(root,ref) in enumerate(zip(roots,refs)):
    e=eng.Engine(str(A/'weights.npz'))
    e.tt.fill(0)
    b=chess.Board()
    for u in root['moves']:
        e.set_position(b.fen())
        b.push_uci(u)
    assert root['fen']==b.fen()==ref['fen']
    ret=e.search(root['fen'],1000000,1000000,max_depth=15,allow_rescue=False)
    it=[{a:b for a,b in row.items() if a!='ms'} for row in e.last_info['iterations']]
    assert it==ref['it'] and list(ret)==ref['ret'] and e.last_info['stats']['nodes']==ref['nodes'],(i,ret,ref['ret'])
    n,ns=map(int,e.sinfo[12:14])
    assert 0<=n<=400000 and 0<=ns<=24000
    r=e.sinfo[65536:2065536].reshape(-1,5)[:n]
    q=e.sinfo[2065536:].reshape(-1,208)[:ns]
    assert np.all((r[:,1]>=0)&(r[:,1]<r[:,3])&(r[:,3]<ref['nodes']))
    assert np.all((q[:,1]>=0)&(q[:,1]<=q[:,3]))
    ok=(q[:,48::2]==q[:,4:5])&(q[:,49::2]==q[:,5:6])
    assert np.all(ok.sum(1)==1)
    np.savez_compressed('raw%02d.npz'%i,nodes=ref['nodes'],counts=e.sinfo[128:768].reshape(5,128),ranges=r.astype('i4'),cases=q)
    print(i,ref['nodes'],n,ns,flush=True)
    del e,r,q
