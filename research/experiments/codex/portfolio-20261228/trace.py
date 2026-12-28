"""Trace original Product T13's own searches, from immutable match records."""
import sys, io, json, gzip, csv
from pathlib import Path
from collections import defaultdict, Counter
from statistics import median
sys.path.insert(0,str(Path(__file__).resolve().parent))
from inventory import HERE, REF, PRIMARY, PREFIX, files, stream, table
from games import NEXT, PRE, NOW, FRESH

GROUPS={**NEXT,FRESH:'product-fresh',PRE+'product1024-match':'product',
        NOW+'product2048-match':'2048',NOW+'product1024-cross-match':'cross'}
PHASES=['29-32','21-28','13-20','5-12','2-4']

def phase(n):
    return PHASES[0 if n>28 else 1 if n>20 else 2 if n>12 else 3 if n>4 else 4]

def by_clock(key):
    return 'long' if key.endswith('-long') or key=='product-fresh' else 'fast'

def logs():
    groups={}
    for p,h,size in files(REF[PRIMARY]):
        if not (p.startswith(PREFIX) and p.endswith('/match.jsonl.gz')):continue
        path=p.removeprefix(PREFIX)
        for folder,name in GROUPS.items():
            if path.startswith(folder+'/'):
                assert h not in groups
                groups[h]=(name,path)
                break
    for h,raw in stream(groups):
        key,path=groups[h]
        rows=[]
        for line in gzip.GzipFile(fileobj=io.BytesIO(raw)):
            v=json.loads(line)
            if v['event']=='move':
                assert not v['failure'] and not v['response']['fallback']
                rows.append(v)
            elif v['event']=='game':
                assert len(rows)==v['played']>0
                assert v['white']==rows[0]['white'] and all(x['pair']==v['pair'] for x in rows)
                yield key,v,rows
                rows=[]
        assert not rows

def read(name):
    return csv.DictReader((HERE/name).read_text(encoding='utf-8').splitlines(),delimiter='\t')

def result(v,who):
    x={'1-0':2,'0-1':0,'1/2-1/2':1}[v['result']]
    return x if v['white']==who else 2-x

def annotate(x):
    b=x['request']['fen'].split()[0]
    pieces=sum(map(str.isalpha,b))
    return dict(ply=x['ply'],pieces=pieces,phase=phase(pieces),queens=int('q' in b and 'Q' in b),
                score=x['response']['score_cp'],clock=x['before_ms']/1000,cost=x['elapsed_ms']/1000,
                move=x['response']['move'],depth=x['response']['depth'],nodes=x['response']['nodes'])

def main():
    stats=defaultdict(Counter)
    transition=defaultdict(Counter)
    game_rows=[]
    points=defaultdict(Counter)
    fav_start=defaultdict(list)
    endings=defaultdict(Counter)
    threshold_rows=[]
    seen=set()
    recorded={(a['trial'],a['fen'],white):int(a['trial_'+white+'_halfpoints'])
               for a in read('paired.tsv') for white in ('white','black') if a['trial'] in GROUPS.values()}
    for key,v,rows in logs():
        time=by_clock(key)
        t13='trial' if key in ('product-fresh','product') else 'control'
        fen=rows[0]['request']['fen']
        side='white' if v['white']=='trial' else 'black'
        identity=(key,fen,side)
        assert identity not in seen and recorded[identity]==result(v,'trial')
        seen.add(identity)
        points[key]['games']+=1
        points[key]['calls']+=len(rows)
        scored=[annotate(x) for x in rows if x['engine']==t13 and x['response']['score_cp'] is not None]
        assert scored
        out=result(v,t13)
        first=scored[0]
        half=out-1
        if time=='fast' and v['white']==t13:
            assert first['ply']==16
            fav_start[fen].append((first['move'],first['score'],out))
        for i,x in enumerate(scored):
            a=x['score']
            st=stats[key,x['phase']]
            st['searches']+=1
            st['seconds']+=x['cost']
            st['both_queens']+=x['queens']
            if abs(a)<=100:
                st['close']+=1
                st['close_s']+=x['cost']
            if abs(a)>200:st['settled_s']+=x['cost']
            if i+1==len(scored):continue
            y=scored[i+1]
            if abs(a)<=100 and y['ply']==x['ply']+2:
                t=transition[key,x['phase']]
                t['at_risk']+=1
                t['seconds']+=x['cost']
                t['depth']+=x['depth']
                t['drop30']+=a-y['score']>=30
                t['drop50']+=a-y['score']>=50
                t['drop100']+=a-y['score']>=100
                t['gain50']+=y['score']-a>=50
                t['drop50_loss']+=a-y['score']>=50 and out==0
        if half:
            for cutoff in (50,100,150):
                # Earliest T13 search in the final uninterrupted run beyond this margin.
                i=len(scored)
                while i and scored[i-1]['score']*half>=cutoff:i-=1
                if i==len(scored):continue
                x=scored[i]
                old=scored[i-1] if i else None
                threshold_rows.append((key,time,'W' if half>0 else 'L',cutoff,x['ply'],x['pieces'],
                       x['phase'],x['queens'],round(x['clock'],3),x['score'],x['depth'],int(i==0),
                       old['score'] if old else '',old['depth'] if old else '',
                       round(old['cost'],4) if old else '',i+1,len(scored)-i,fen,side))
        reason=v['termination']
        st=endings[key,reason]
        last=scored[-1]
        st['games']+=1
        st['clock_sum']+=last['clock']
        st['ply_sum']+=last['ply']
        st['pieces_sum']+=last['pieces']
        st['short']+=last['ply']<=50
        st['still_opening']+=last['ply']<40
        st['many_pieces']+=last['pieces']>=21
        st['edge_recent']+=max(x['score'] for x in scored[-6:])>=50
        st['edge_anytime']+=max(x['score'] for x in scored)>=50
        st['edge_pawn']+=max(x['score'] for x in scored)>=100
        game_rows.append((key,time,half,reason,len(rows),first['score'],first['depth'],last['score'],
              last['pieces'],last['ply'],round(last['clock'],3),len(scored),round(sum(x['cost'] for x in scored),3),
              first['move'],fen,side))
    assert seen==set(recorded)
    def totals(name,data,columns):
        table(name,('trial','group',*columns),[(key,g,*(round(s[k],5) for k in columns)) for (key,g),s in sorted(data.items())])
    totals('exposure.tsv',stats,'searches seconds both_queens close close_s settled_s'.split())
    totals('surprises.tsv',transition,'at_risk seconds depth drop30 drop50 drop100 gain50 drop50_loss'.split())
    totals('endings.tsv',endings,'games clock_sum ply_sum pieces_sum short still_opening many_pieces edge_recent edge_anytime edge_pawn'.split())
    table('roots.tsv','trial clock t13_result end played first_cp first_depth last_cp last_pieces last_ply last_clock_s t13_scored t13_time_s first_move fen trial_as'.split(),sorted(game_rows))
    table('turn.tsv','trial clock side margin ply men phase queens seconds score depth at_start prior_score prior_depth prior_cost_s #own left_inclusive fen trial_as'.split(),sorted(threshold_rows))
    repeated=[]
    for f,g in sorted(fav_start.items()):
        m=Counter(x[0] for x in g)
        separation=sum(v*(len(g)-v) for v in m.values())
        repeated.append((f,len(g),len(m),max(m.values()),separation,len(g)*(len(g)-1),
                         min(x[1] for x in g),max(x[1] for x in g),sum(x[2] for x in g)))
    table('repeats.tsv','fen observations responses mode_count disagreements comparisons min_cp max_cp t13_halfpoints'.split(),repeated)
    table('logs.tsv',('trial','games','calls'),[(k,s['games'],s['calls']) for k,s in sorted(points.items())])
    print(len(seen),sum(v['calls'] for v in points.values()),'all calls',sum(s['searches'] for s in stats.values()),'T13 reports')

if __name__=='__main__':
    assert __debug__
    main()
