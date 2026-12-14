from base import *
import textwrap
A=R.parent
T=A.parent/'net4-quiet-time'
def generate():
    src=(A/'engines/audit/zsearch.py').read_text(encoding='utf8')
    b=src.index('    if CORRECTIONS and common_dead_material',src.index('def negamax('))
    z=src.index('    prev_pt = ss[row - 1',b)
    src=src[:b]+'''    fork = len(sinfo) == 24 and sinfo[12] == ply
    if fork:
        row = ply+SS_OFF
        key = hs[st[ST_HISTLEN]+ply]
        tt_move = sinfo[13]
        static_eval = sinfo[14]
        improving = sinfo[15] != 0
        raw = sinfo[16]
        pkey = sinfo[17]
        side = st[ST_SIDE]
        excluded = 0
        is_root = False
        incheck = False
        pv_node = False
        tt_ext = 0
        yes = ply >= 0
        no = ply < 0
    else:
'''+textwrap.indent(src[b:z],'    ')+src[z:]
    start=src.index('    audit = len(sinfo)')
    end=src.index('    alpha_orig = alpha',start)
    src=src[:start]+'''    record = -1
    entry = sinfo[SI_NODES]
'''+src[end:]
    a=src.index('        if audit and quiet0')
    b=src.index('        # move-count',a)
    src=src[:a]+src[b:]
    src=edit(src,'''        if is_quiet and m != tt_move:
            nq += 1''','')
    a=src.index('                    before = root_n0')
    b=src.index('                    bonus = min',a)
    src=src[:a]+src[b:]
    a=src.index('    if audit:')
    b=src.index('    if legal == 0:',a)
    src=src[:a]+'''    if fork:
        sinfo[19] = legal
    if record >= 0:
        sinfo[record+11] = best-beta
        sinfo[record+12] = sinfo[SI_NODES]-entry
        sinfo[record+13] = legal
'''+src[b:]
    src=edit(src,'        move_score = sc[i]',(R/'fork.txt').read_text()+'\n        move_score = sc[i]')
    return src
if __name__=='__main__':
    plan=read(A/'build.json')
    path=R/'engines'/'audit';path.mkdir(parents=True)
    files={}
    for f,h in plan['original'].items():
        assert sha(T/'engines/pin'/f)==h
        dst=path/f
        dst.write_bytes(generate().encode() if f=='zsearch.py' else (T/'engines/pin'/f).read_bytes())
        files[f]=sha(dst)
    plan['engines']['audit']=files
    save(R/'build.json',plan)
    cases=read(T/'timed-cases.json')
    assert not {c['game'] for c in cases}&{c['game'] for c in read(A/'cases.json')}
    for i in range(6):
        d=read(T/f'raw/timed-{i%2}-{i}.json')
        assert d['arm']=='pin'
        for r in d['rows']:cases[r['index']]['its']=[v for v in r['iterations'] if v['nodes']<=400000]
    print(sum(c['its'][-1]['nodes'] for c in cases))
    save(R/'cases.json',cases)
