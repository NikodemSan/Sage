"""Descriptive, game-oriented rates. No model or parameter fits."""
from collections import Counter, defaultdict
from statistics import mean,median
from inventory import R,CPUS,read,store,sha
def rows():
    v=read(R/'verified.json')
    assert sha(R/'decisions.json')==v['sha'] and sha(R/'collected.json')==v['collected']
    data=read(R/'decisions.json')
    assert v['rows']==len(data)==20648
    return data
def phase(d):
    return '1-8' if d['pc']<=8 else '9-20' if d['pc']<=20 else '21-32'
def move_kind(d):
    if d['promotion']:return 'promotion'
    if d['capture']:return 'capture'
    if d['check']:return 'quiet check'
    return 'other quiet'
def summarize(group):
    games=lambda xs:len({v['round'] for v in xs})
    n=len(group)
    h=[v for v in group if v['flag']]
    p=[v for v in group if v['primary']]
    u=[v for v in group if v['control']]
    return dict(decisions=n,games=games(group),disagree=sum(not v['agreement'] for v in group),
        flags=len(h),shallow_primary=sum(v['first']['strong'] for v in h),
        flags_still_flagged=sum(v['second']['flag'] for v in h),
        flags_reversed=sum(v['second']['delta2k']<=-160 for v in h),
        flags_nonpositive=sum(v['second']['delta2k']<=0 for v in h),
        primary=len(p),affected=games(p),per_1000=1000*len(p)/n if n else None,
        affected_nonscoring=games([v for v in p if v['score']!=1]),
        controls=len(u),new_in_controls=sum(v['second']['strong'] for v in u),
        median_ms=median(v['decision']['elapsed_ms'] for v in group) if n else None,
        median_event_ms=median(v['decision']['elapsed_ms'] for v in p) if p else None)
def table():
    return dict(phase=lambda v,d:phase(d),game_stage=lambda v,d:'early' if d['own']<=20 else 'later',
        score=lambda v,d:['loss','draw','win'][int(2*v['score'])],source=lambda v,d:v['source'],
        time=lambda v,d:'under20s' if d['before_ms']<20000 else '20 to 60s' if d['before_ms']<60000 else '60s+',
        cost=lambda v,d:'under0.5' if d['elapsed_ms']<500 else '0.5-2' if d['elapsed_ms']<2000 else '2+',
        move=lambda v,d:move_kind(d),depth=lambda v,d:'<16' if d['depth']<16 else '16-20' if d['depth']<=20 else '21+',
        repeated=lambda v,d:'third' if d['draw3'] else 'second' if d['repeat2'] else 'other',
        seen=lambda v,d:'yes' if d['repeat'] else 'no', colour=lambda v,d:'white' if v['colour'] else 'black',
        incheck=lambda v,d:'yes' if d['in_check'] else 'no',
        engine_score=lambda v,d:'<=-100' if d['score_cp']<=-100 else '>=100' if d['score_cp']>=100 else 'close')
def groups(data,fn):
    bins=defaultdict(list)
    for v in data:bins[fn(v,v['decision'])].append(v)
    return {k:summarize(xs) for k,xs in bins.items()}
def targets(data):
    a={}
    for v in data:
        if v['primary']:
            a.setdefault(str(v['round']),dict(event=v['decision']['ply'],control=None))
    for v in data:
        k=str(v['round'])
        if v['control'] and k in a:
            assert a[k]['control'] is None
            a[k]['control']=v['decision']['ply']
    return a
def main():
    data=rows()
    a=targets(data)
    first=[v for v in data if v['primary'] and v['decision']['ply']==a[str(v['round'])]['event']]
    assert len(a)==len(first)
    report=dict(total=summarize(data),by={k:groups(data,f) for k,f in table().items()},
          first={k:dict(Counter(f(v,v['decision']) for v in first)) for k,f in table().items()},
          eligible_replay=len(a)>=12,verified=sha(R/'verified.json'),script=sha(R/'diagnose.py'))
    store(R/'survey-report.json',report)
    store(R/'targets.json',a)
    print(report['total']);print(report['first'])
if __name__=='__main__':
    assert __debug__
    main()
