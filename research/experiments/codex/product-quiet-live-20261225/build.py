"""Build private copies. Require exact source hashes, model and split."""
from pathlib import Path
import gzip
import hashlib
import json
import os
import shutil
import sys

R = Path(__file__).resolve().parent
D = R.parent
MAIN = D/'sage-main-product'
Q = D/'net4-product-quiet-access'
P = D/'net4-product-quiet-policy'
A = D/'net4-product-search-audit'
SF = D/'net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe'
SOURCE = '67a5bf6a0152e6b7a0d98f78da6f1cadf2104038'
T13 = 'b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
SF_SHA = 'c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
ARMS = ('base','trial','cap_base','cap_trial')
LIMIT = 163840
JUDGE = 262144
CPUS = (0,2,4,6,8,10)
NAMES = 'agent.py zsearch.py zboard.py zeval.py zengine.py sl_spec.py weights.npz'.split()
PENDING = '''
    rank_pending = (mode >= 1 and not is_root and not pv_node and not incheck
                    and excluded == 0 and 3 <= depth <= 6 and abs(alpha) <= 600 and beta == alpha+1)
    ranked = False
'''
REORDER = '''
        if rank_pending and m != tt_move and not (m & (F_CAPTURE | M_PROMO)):
            rank_pending = False
            if i+1 < n:
                enemy_king = st[ST_KSQ_B] if side == WHITE else st[ST_KSQ_W]
                rank_remaining(bd, mv, sc, i, n, side, enemy_king, acc[ply,0,w1.shape[1]+15],
                               prev_pt, prev2_pt, history, cont)
                ranked = True
                m = pick_next(bd, mv, sc, n, i, sbuf)
'''


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def persist(p,data):
    blob = (json.dumps(data, sort_keys=True, allow_nan=False, separators=(',',':'))+'\n').encode()
    if p.is_file():
        assert blob == p.read_bytes(),p
    else:
        p.parent.mkdir(parents=True,exist_ok=True)
        temp = p.with_name(p.name+'.writing')
        with temp.open('xb') as f:
            f.write(blob)
        temp.rename(p)


def splice(s, old, new):
    assert s.count(old) == 1,old
    return s.replace(old,new)


def ranked(z):
    a,b = z.split('def negamax(',1)
    a = splice(a,'from zeval import evaluate, nn_push',
                 'from zeval import evaluate, nn_push\nfrom zquiet import rank_remaining')
    b = splice(b,'    for i in range(n):',PENDING+'\n    for i in range(n):')
    b = splice(b,'        move_score = sc[i]',REORDER+'        move_score = sc[i]')
    b = splice(b,'                if move_score >= SC_COUNTER:',
                 '                if (ranked and (move_score & 1)) or move_score >= SC_COUNTER:')
    return a+'def negamax('+b


def capped(z):
    return splice(z,'    sinfo[SI_CHECK] += 1',
        '    if sinfo[SI_NODES] >= 163840:\n        sinfo[SI_STOP] = 1\n        return\n    sinfo[SI_CHECK] += 1')


def data():
    q = A/'search.jsonl'
    buf = q.read_bytes() if q.exists() else gzip.decompress(Path(str(q)+'.gz').read_bytes())
    assert hashlib.sha256(buf).hexdigest()=='62938c8d962f67ac233b6fe869c91da104f67dabddb7f56c7b244483b9de04b4'
    rows = list(map(json.loads,buf.splitlines()))
    assert sha(Q/'reserve.json')=='1fa2e3ee612f49b1c609c98dde4f82990271fa0806da6a97d3548e43038a8ad7'
    ids = read(Q/'reserve.json')
    assert len(set(ids))==len(ids)==328 and not set(ids).intersection(t['id'] for t in read(Q/'roots.json'))
    study = []
    for j,i in enumerate(ids):
        r = rows[i]
        assert r['id']==i and r['control']['nodes']==LIMIT
        t = {k:r[k] for k in ('id','game','fen','history','pieces','eco')}
        t['slot'] = j
        c = r['control']
        t['control'] = {k:c[k] for k in ('depth','move','nodes','partial','score_cp','stats')}
        t['control']['iterations'] = [{k:v for k,v in it.items() if k!='ms'} for it in c['iterations']]
        study.append(t)
    assert len(set(t['game'] for t in study))==len(study)
    return study


def verify(arms=ARMS):
    lock = read(R/'inputs.json')
    for n,h in lock['sources'].items():
        assert sha(R/n)==h,n
    for name in arms:
        for n,h in lock['engines'][name].items():
            assert sha(R/name/n)==h,(name,n)
    return sha(R/'inputs.json')


def main():
    assert __debug__
    assert sha(MAIN/'provenance.json')=='7f42f493f574c84a15066cab4307e7aff2867e7a08e540f83d08bf471331dc63'
    pins=read(MAIN/'provenance.json')['file_sha256']
    assert len(pins)==77 and pins['weights.npz']==T13
    assert sha(P/'heldout.json')=='bbe550992c04bf7fc5755bad0ffe98cf3ae2ace9738b711b60e05c1e90975f52'
    h = read(P/'heldout.json')
    assert h['statistical_pass'] and all(sha(P/n)==s for n,s in h['code'].items())
    assert sha(SF)==SF_SHA
    assert all(sha(MAIN/n)==pins[n] for n in NAMES)
    weights = read(P/'coefficients.json')['coefficients']
    assert len(weights)==951 and max(map(abs,weights))<32768
    assert not any((R/k).exists() for k in ARMS)
    q = (P/'quiet.py').read_text('utf8')+'\nWEIGHTS = np.array([\n'
    for i in range(0,len(weights),16):
        q += '    '+', '.join(map(str,weights[i:i+16]))+',\n'
    q += '], np.int16)\n\n\n'+(R/'rank.py').read_text('utf8').split('\n',1)[1].lstrip('\n')
    compile(q,'zquiet.py','exec')
    persist(R/'cases.json',data())
    engines = {}
    for name in ARMS:
        folder = R/name
        folder.mkdir()
        for n in NAMES:
            if n=='zsearch.py' and name!='base':
                z = (MAIN/n).read_text('utf8')
                if name.endswith('trial'):
                    (folder/'zquiet.py').write_bytes(q.encode())
                    z = ranked(z)
                if name.startswith('cap_'):
                    z = capped(z)
                compile(z,n,'exec')
                (folder/n).write_bytes(z.encode())
            else:
                shutil.copyfile(MAIN/n,folder/n)
        engines[name] = {p.name:sha(p) for p in folder.iterdir()}
    files='PLAN.md rank.py build.py cases.json'.split()
    persist(R/'inputs.json',dict(sources={n:sha(R/n) for n in files},engines=engines,origin=SOURCE,
                                 collection=h['collection'],policy=h['code'],teacher=SF_SHA))
    print('input',verify(),len(read(R/'cases.json')))


if __name__=='__main__':
    main()
