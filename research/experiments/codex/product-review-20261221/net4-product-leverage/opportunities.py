"""Relate older Product flags to the actual game, timing and replay. No searches."""
import csv,statistics
from collections import Counter,defaultdict
from games import R,D,SURVEY,read,sha,old,wdl,emit

def material(pc):
    return '29+' if pc>=29 else '21-28' if pc>=21 else '16-20' if pc>=16 else '9-15' if pc>=9 else '<9'
def groupseq(entries,field):
    out=defaultdict(list)
    for e in entries:out[str(e[field])].append(e)
    return out
def split(x):
    a=x['alt']['expect2k'];b=x['played']['expect2k']
    assert a-b==x['delta2k'] and a-b>=160
    u=max(0,a-1000)-max(0,b-1000)
    v=max(0,1000-b)-max(0,1000-a)
    assert u+v==a-b
    return dict(up=u/2000,down=v/2000,best=a/2000,played=b/2000,
        role='convert' if u>v else 'defend' if u<v else 'even',gap=(a-b)/2000,
        reply=x['played']['pv'][1] if len(x['played']['pv'])>=2 else None)
def describe(seq):
    n=len(seq)
    if not n:return dict(n=0)
    results=wdl(x['points'] for x in seq)
    results.update(crowded=sum(x['pc']>=21 for x in seq),large_clock=sum(x['clock']>=60000 for x in seq),
        first20=sum(x['own']<=20 for x in seq),agreed_role=sum(x['lo']['role']==x['hi']['role'] for x in seq),
        reply_chosen=sum(x['actual'] is not None and x['actual']==x['hi']['reply'] for x in seq),
        lines_agree=sum(x['hi']['reply']==x['lo']['reply'] for x in seq),both_match=sum(x['actual'] is not None and x['actual']==x['hi']['reply']==x['lo']['reply'] for x in seq),
        persistent=sum(x['replay']=='persistent' for x in seq),recovered=sum(x['replay']=='recovered' for x in seq),
        med_before=statistics.median(x['clock'] for x in seq),med_own=statistics.median(x['own'] for x in seq),med_pc=statistics.median(x['pc'] for x in seq))
    for key in ('hi','lo'):
        s=[x[key] for x in seq]
        results[key]=dict(gap=sum(x['gap'] for x in s),up=sum(x['up'] for x in s),down=sum(x['down'] for x in s),
                           mean=sum(x['gap'] for x in s)/n,role=dict(Counter(x['role'] for x in s)))
    return results
def inputs():
    a=SURVEY/'decisions.json';b=SURVEY/'replays.tsv'
    assert sha(a)=='1916f0ba6bca356c9c375dcc4fa7c01bd6198c9781c6f6ea423eaacb90108c9e'
    assert sha(b)=='fa19b2831bae6dc35ca0f25aadf7b82d2cfeaf7e0097a0f7d528ea7853c29d46'
    with b.open() as f: rep={int(r['round']):r for r in csv.DictReader(f,delimiter='\t') if r['role']=='event'}
    return read(a),rep
def main():
    assert __debug__
    rows,rep=inputs()
    games={g['round']:g for g in old()}
    assert len(games)==360 and len(rows)==20648 and len(rep)==65
    hist={r:{t['ply']:t for t in g['timeline']} for r,g in games.items()}
    flags=[];first={};wide=defaultdict(list)
    for a in sorted(rows,key=lambda x:(x['round'],x['decision']['ply'])):
        g=a['round'];d=a['decision'];p=d['ply'];pc=d['pc']
        assert hist[g][p]==d and d['eligible'] and games[g]['score']==a['score']
        assert ('first' in a)==(not a['agreement'])
        wide[material(pc)].append(a)
        if not a['primary']:continue
        assert a['first']['strong'] and a['second']['strong']
        lo,hi=split(a['first']),split(a['second'])
        act=hist[g].get(p+1,{}).get('move')
        record=dict(game=g,points=a['score'],piece_group=material(pc),pc=pc,ply=p,own=d['own'],clock=d['before_ms'],
                    score_cp=d['score_cp'],played=d['move'],choice=a['alt'],lo=lo,hi=hi,actual=act,role=hi['role'],
                    reply=act==hi['reply'],source=a['source'],replay=None)
        if g not in first:
            z=rep[g]
            assert int(z['ply'])==p and z['fen']==d['fen'] and z['alternative']==a['alt'] and z['played']==d['move']
            record['replay']='excluded' if z['status']!='verified' else 'recovered' if z['recovered']=='True' else 'persistent'
            first[g]=record
        flags.append(record)
    assert len(flags)==100 and len(first)==65
    f=list(first.values())
    base={}
    for k,seq in wide.items():
        # Raw 320k flags including alternative errors; consensus choices equal zero.
        v=[r.get('first',{}).get('cp',0) for r in seq]
        base[k]=dict(n=len(seq),disagree=sum(not r['agreement'] for r in seq),cp20=sum(x>=20 for x in v),
            cp40=sum(x>=40 for x in v),reverse40=sum(x<=-40 for x in v),cp40_per_1000=1000*sum(x>=40 for x in v)/len(v),
            mean=sum(v)/len(v),both=sum(r['primary'] for r in seq),time_s=sum(r['decision']['elapsed_ms'] for r in seq)/1000)
    res={'all':describe(flags),'first':describe(f),'nonwins':describe([x for x in f if x['points']<1]),
         'persistent_nonwins':describe([x for x in f if x['points']<1 and x['replay']=='persistent']),'allEligible':base}
    for k in ['points','piece_group','role','replay','reply','source']:
        res[k]={j:describe(s) for j,s in groupseq(f,k).items()}
    res['crowded']=describe([x for x in f if x['pc']>=21])
    res['rest']=describe([x for x in f if x['pc']<21])
    res['draws_crowded']=describe([x for x in f if x['pc']>=21 and x['points']==.5])
    res['crowded_persistent_nonwins']=describe([x for x in f if x['pc']>=21 and x['points']<1 and x['replay']=='persistent'])
    res['byRole']={j:{k:describe(group) for k,group in groupseq(s,'role').items()} for j,s in groupseq(f,'points').items()}
    emit('flags.json',flags);emit('opportunities.json',res)
    for j,q in [('first',res['first']),('draws',res['points']['0.5']),('losses',res['points']['0.0']),('persistent',res['replay']['persistent']),
                ('persistent_nonwins',res['persistent_nonwins']),('crowded_persistent_nonwins',res['crowded_persistent_nonwins'])]:
        print(j, *(q[k] for k in ('n','crowded','first20','large_clock','reply_chosen','both_match')),q['hi'],q['lo']['role'])
    for k,v in base.items():
        print(k,v['n'],v['both'],round(v['cp40_per_1000'],2),v['cp40'],v['reverse40'],round(v['mean'],2))
if __name__=='__main__':main()
