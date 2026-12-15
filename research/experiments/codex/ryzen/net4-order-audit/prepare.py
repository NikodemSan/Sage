from base import *
import random
P=R.parent/'net4-reply-time'
def patch_audit(s):
    s=edit(s,'SI_SIZE = 12','''SI_SIZE = 12
JBASE = 2 * TT_SIZE
REC = 32 + 4096 * 100
# sinfo layout: 12=loop count,13=sample count,14=eligible count,15=seed
''')
    s=edit(s,'    tt[2 * idx] = (key & KEY_HI)', '''    if len(tt) > JBASE and tt[JBASE] > 0:
        jj = JBASE + tt[JBASE]
        if jj + 2 >= len(tt):
            raise ValueError("journal overflow")
        tt[jj] = 2 * idx
        tt[jj+1] = tt[2 * idx]
        tt[jj+2] = old
        tt[JBASE] += 3
    tt[2 * idx] = (key & KEY_HI)''')
    a,b=s.split('def negamax(')
    b=edit(b,'    alpha_orig = alpha','''    audit = len(sinfo) > REC and not is_root and excluded == 0
    entry = sinfo[SI_NODES]
    quiet0 = -1
    nq = 0
    cutkind = 0
    before = -1
    alpha_orig = alpha''')
    b=edit(b,'        # move-count, futility, history and SEE pruning', (R/'probe.txt').read_text()+'\n        # move-count, futility, history and SEE pruning')
    b=edit(b,'        legal += 1','''        legal += 1
        if is_quiet and m != tt_move:
            nq += 1''')
    b=edit(b,'                    bonus = min(HIST_BONUS_MULT','''                    before = root_n0
                    cutkind = 1 if m == tt_move else (2 if move_score >= SC_GOOD_CAP else (3 if is_quiet else 4))
                    bonus = min(HIST_BONUS_MULT''')
    b=edit(b,'    if legal == 0:', '''    if audit:
        ix = REC + 10*sinfo[12]
        if ix+9 >= len(sinfo):
            raise ValueError("loops overflow")
        sinfo[12] += 1
        sinfo[ix] = entry
        sinfo[ix+1] = quiet0
        sinfo[ix+2] = before
        sinfo[ix+3] = sinfo[SI_NODES]
        sinfo[ix+4] = depth
        sinfo[ix+5] = cutkind
        sinfo[ix+6] = legal
        sinfo[ix+7] = nq
        sinfo[ix+8] = pv_node + 2*incheck + 4*cut_node + 8*(tt_move != 0)
        sinfo[ix+9] = ply
    if legal == 0:''')
    return a+'def negamax('+b

def prepare():
    plan=read(P/'build.json')
    assert plan['source']=='5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38'
    assert plan['net']=='e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6'
    path=R/'engines'/'audit';path.mkdir(parents=True)
    files={}
    for f,h in plan['engines']['pin'].items():
        src=P/'engines'/'pin'/f
        assert sha(src)==h
        dst=path/f
        if f=='zsearch.py':dst.write_bytes(patch_audit(src.read_text(encoding='utf8')).encode())
        else:dst.write_bytes(src.read_bytes())
        files[f]=sha(dst)
    save(R/'build.json',dict(source=plan['source'],net=plan['net'],original=plan['engines']['pin'],engines={'audit':files}))
    cases=read(P/'timed-cases.json')
    fam=sorted(set(c['eco'][:2] for c in cases))
    random.Random(141217).shuffle(fam)
    test=fam[:round(len(fam)/3)]
    for cpu in CPUS:
        for ph in range(3):
            v=read(P/'evidence'/f'cpu{cpu}'/f'phase-{ph}.json')
            if v['arm']!='pin':continue
            for r in v['rows']:
                c=cases[r['index']]
                assert 'its' not in c
                c.update(test=c['eco'][:2] in test,prime=r['prime'],its=[i for i in r['iterations'] if i['nodes']<=400000])
    assert all(c['its'] for c in cases)
    save(R/'cases.json',cases)
    print(len(test),len(fam),sum(c['test'] for c in cases),sum(c['its'][-1]['nodes'] for c in cases))
if __name__=='__main__':prepare()
