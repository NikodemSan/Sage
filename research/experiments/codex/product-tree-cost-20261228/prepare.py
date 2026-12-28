"""Attach labeled timestamp boundaries to two exact, archived Product players."""
from pathlib import Path
import json,hashlib,sys
R=Path(__file__).resolve().parent
P=R.parent/'net4-product-integer'
L=R.parent/'net4-product-quiet-live'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())
def put(f,b):
    f.parent.mkdir(parents=True,exist_ok=True)
    if isinstance(b,str):b=b.encode()
    if f.suffix=='.py':compile(b,f.name,'exec')
    if f.exists():assert f.read_bytes()==b,f.name
    else:f.open('xb').write(b)
def doc(f,obj):
    put(f,json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n')

STAGES=['idle','entry','exit','front','check','hash','eval','preloop','gen','order','pick','prune','push','make','gives_check','reduction','feedback','unmake','history','store']
STAGES+=['q_'+n for n in ('front','check','hash','eval','preloop','gen','order','pick','prune','push','make','feedback','unmake','store')]
def instrument(s):
    assert s.count('SI_SIZE = 12')==1
    s=s.replace('SI_SIZE = 12','SI_SIZE = 176\nfrom probe import mark')
    out=[]
    def line(v):out.append(indent+v)
    def switch(key):
        tag='q_'+key if q and key not in ('entry','exit') else key
        line('mark(sinfo, '+str(STAGES.index(tag))+')')
    active=False
    for row in s.splitlines():
        z=row.strip()
        indent=row[:len(row)-len(row.lstrip())]
        if z.startswith('def qsearch(') or z.startswith('def negamax('):
            q=z.startswith('def qsearch(')
            active=True
            first=True
        elif z.startswith('@'):active=False
        if not active:
            out.append(row)
            continue
        if first and z in ('sinfo[SI_NODES] += 1','ply = st[ST_PLY]'):
            first=False
            if not q:
                line('if st[ST_PLY] == 0: sinfo[12] = 0')
            switch('front')
        if z.startswith('incheck = attacked'):switch('check')
        if z.startswith('key = hs['):switch('hash')
        if z.startswith(('return qsearch(','score = -qsearch(','score = -negamax(','v = negamax(')):
            switch('entry')
        elif z.startswith('return '):switch('exit')
        if z.startswith('raw = evaluate('):switch('eval')
        if z.startswith(('stand = corrected(','pkey = st[ST_PAWN_KEY]')):switch('preloop')
        if z.startswith('n = gen_moves('):switch('gen')
        if z.startswith('score_moves(') or (q and z=='for i in range(n):' and out[-1].lstrip().startswith('n = gen_moves(')):
            switch('order')
        if z.startswith('m = pick_next('):switch('pick')
        if z.startswith('move_score = sc[') or (q and z=='if not incheck:' and 'pick_next' in out[-1]):
            switch('prune')
        if z.startswith('nn_push('):switch('push')
        if z.startswith('if not make_move('):switch('make')
        if z.startswith('gives_check = attacked('):switch('gives_check')
        if z.startswith('ext = tt_ext'):switch('reduction')
        if z.startswith('unmake_move('):switch('unmake')
        if z.startswith('if score > best:'):switch('feedback')
        if z.startswith('bonus = min(HIST_'):switch('history')
        if z.startswith('tt_store('):switch('store')
        if z=='for i in range(n):' and not q:
            line('sinfo[160]+=n')
        if z=='move_score = sc[i]':
            line('sinfo[161]+=n-i')
        out.append(row)
        if z.startswith('if depth <= 8 and legal >= lmp_limit:') or z.startswith('if not incheck and lmr_d <= 8 and static_eval'):
            line('    sinfo[162]+=1')
            line('    sinfo[163]+=n-i')
        if z.startswith('if legal >= 2:') and q:line('    sinfo[164]+=1')
        if z.startswith('if not make_move('):
            line('    sinfo[165]+=1')
        if z in ('mode, tbl_mg, tbl_eg, acc, w1, w2, b2, yes, c_cut)','mode, tbl_mg, tbl_eg, acc, w1, w2, b2, no, a_cut)'):
            indent='            ' if 'c_cut' in z else '        '
            switch('feedback')
    result='\n'.join(out)+'\n'
    for k in range(1,len(STAGES)):
        assert ('mark(sinfo, '+str(k)+')') in result,(k,STAGES[k])
    return result

def build():
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    assert sha(P/'inputs.json')=='e4dcc87e5dc787bbd5e2c52d9304d04ec3ffd0f439c1880d7a90c672310bea1e'
    spec=read(P/'inputs.json')
    assert sha(P/'play.py')=='6401eefadfcbd6a9d4b2cdc97ad5d582f9ff4801f691a0092b4280db1e1ad29d'
    assert sha(P/'resource_lane.py')=='ffac39669e17b401e86031655a956ccdd0af10249460c0cfaea41f4eaf028714'
    assert sha(L/'cases.json')==spec['histories'] and sha(L/'timing1.json')==spec['previous']
    variants={}
    for a,pins in spec['engines'].items():
        out=R/a
        for n,h in pins.items():
            path=P/a/n
            assert sha(path)==h
            put(out/n,instrument(path.read_text()) if n=='zsearch.py' else path.read_bytes())
        variants[a]={n:sha(out/n) for n in pins}
    scripts={n:sha(R/n) for n in ['prepare.py','probe.py','measure.py','report.py','PLAN.md']}
    doc(R/'frozen.json',dict(players=variants,source=sha(P/'inputs.json'),stages=STAGES,
        play=sha(P/'play.py'),lane=sha(P/'resource_lane.py'),histories=spec['histories'],
        timing=spec['previous'],scripts=scripts,slots=list(range(0,328,4))))
    print(sha(R/'frozen.json'))

if __name__=='__main__':build()
