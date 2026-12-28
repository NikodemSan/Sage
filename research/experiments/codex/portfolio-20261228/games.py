"""Header-level, opening-paired recount. No move selection or position scoring."""
from collections import Counter, defaultdict
import sys, gzip
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import csv
import io
import json
import math
from pathlib import PurePosixPath
import re
import tarfile

import numpy as np

from inventory import HERE, PREFIX, PRIMARY, REF, git, stream, table

PRE = 'product-20261219/net4-'
NOW = 'product-review-20261221/net4-'
CONF = PRE + 'product1024-confirmation'
REPL = PRE + 'product1024-recovery'
FRESH = PRE + 'product1024-independent'
SCALE = 'ryzen/state-study/net4-scale812-match'
WIDE = 'width512-20261216/competition'
MIRRORS = {'ryzen/state-study/games.pgn': SCALE, WIDE + '/all-games.pgn': WIDE}
# Key, trial name, first player label, clock, reference
TRIALS = [
    ('api-integration/longer','api30','combination','30+0.3','Net4'),
    ('api-integration/replication','api60','combination','60+0.5','Net4'),
    ('api-integration/clock-tag-paired','tag','combination-clock','60+0.5','combination'),
    ('ryzen/net4-occupancy-vs-pin-120p05','keys','combined','120+0.5','Net4'),
    (PRE+'frontload-120p05','frontload','frontload','120+0.5','Net4'),
    ('ryzen/epoch4/direct','epoch4','candidate','120+0.5','Net4'),
    ('ryzen/mirror-20261215/games/net4-mirror','mirror','mirror','120+0.5','epoch4'),
    (SCALE,'scale812','scale812','120+0.5','epoch4'),
    (WIDE,'512-long','wide512','120+0.5','epoch4'),
    (CONF,'product-repaired','trial','120+0.5','512'),
    (FRESH,'product-fresh','trial','120+0.5','512'),
    ('width512-20261216/match','512','wide512','10+0.1','epoch4'),
    (PRE+'width512-fast-match','keys512','fast512','10+0.1','512'),
    (PRE+'width512-spsa-match','spsa512','trial','10+0.1','512'),
    (PRE+'product1024-match','product','trial','10+0.1','512-T13'),
    (NOW+'product1024-cross-match','cross','trial','10+0.1','product'),
    (NOW+'product2048-match','2048','trial','10+0.1','product')]
for family,group,trial in [('pawn','net4-pawn-key-v9-120p05','pawn-key'),
                           ('occupancy','net4-occupancy-v9-120p05','faster'),
                           ('epoch','epoch4/v9','epoch4')]:
    for who in ('pin',trial):
        TRIALS.append(('ryzen/'+group,family+'-'+who,who,'120+0.5','v9'))

NEXT={
    'product-shared-games-20261221':'shared',
    'product-integer-rematch-20261226':'packed',
    'product-integer-confirm-20261226':'packed-long',
    'product-piece-games-20261227':'piece',
    'product-dense-match-20261227':'dense',
    'product-dense-confirm-20261227':'dense-long',
    'product-walsh-games-20261228':'walsh',
    'product-gain-games-20261227':'gain',
    'product-t80-games-20261228':'t80',
    'product-quiet-lead-games-20261228':'quiet',
    'product-recheck-games-20261228':'recheck',
}
VOID={'product-integer-games-20261226','product-integer-validation-20261226'}
for folder,name in NEXT.items():
    TRIALS.append((folder,name,'trial','120+0.5' if name.endswith('-long') else '10+0.1','product'))

def load():
    with (HERE / 'games-objects.tsv').open(encoding='utf-8') as f:
        obj={r['blob']:r['path'].removeprefix(PREFIX) for r in csv.DictReader(f,delimiter='\t')}
    groups=defaultdict(list)
    for h,b in stream(obj):
        p=obj[h]
        if 'thinkpad' in p:continue
        head=p.split('/')[0]
        if head in VOID:
            # Retain counts only for the abandoned runs.
            groups[head].append(gzip.decompress(b) if p.endswith('.gz') else b)
        elif head in NEXT:
            groups[head].append(gzip.decompress(b) if p.endswith('.gz') else b)
        elif p.endswith('tar.gz'):
            with tarfile.open(fileobj=io.BytesIO(b)) as archive:
                for e in archive:
                    name=PurePosixPath(e.name).name
                    if e.isfile() and name.endswith('.pgn') and not name.startswith('._'):
                        groups['Mac/'+name].append(archive.extractfile(e).read())
        else:
            groups[re.sub(r'/(evidence/)?cpu\d+/.*','',p)].append(b)
    return groups


def records(b):
    text=b.decode('utf-8-sig')
    events=re.split(r'(?m)(?=^\[Event )',text)
    games=[dict(re.findall(r'^\[(\w+) "(.*?)"\]',row,re.M)) for row in events if '[Result ' in row]
    assert len(games)==text.count('[Result ')>0
    return games


def participants(q):
    return {q['White'],q['Black']}


def score(q,trial):
    assert trial in participants(q)
    x={'1-0':2,'1/2-1/2':1,'0-1':0}[q['Result']]
    return x if q['White']==trial else 2-x


def wdl(v):
    return [v.count(k) for k in (2,1,0)]


def ident(q):
    return tuple(q.get(k,'') for k in ('FEN','White','Black','Round','Opening'))


def sources():
    merged={}
    counts=[]
    for p,blobs in sorted(load().items()):
        if p in VOID:
            counts.append([p,len(blobs),sum(b.count(b'[Result ') for b in blobs),'','','excluded before score read','','','',''])
            continue
        games=[q for b in blobs for q in records(b)]
        merged[p]=games
        why='paired'
        if p in MIRRORS: why='duplicate aggregate'
        elif p==CONF: why='262 retained plus 98 voids'
        elif p==REPL: why='replaces 98 voids'
        elif p.startswith('Mac/'):why='historical archive'
        elif not any(t[0]==p for t in TRIALS):why='pilot, historical or discovery'
        white=sorted(set().union(*(participants(q) for q in games)))[0]
        complete=[q for q in games if q['Result']!='*' and white in participants(q)]
        counts.append([p,len(blobs),len(games),len({q.get('FEN') for q in games}),
                       sum(q['Result']=='*' for q in games),why,white,
                       *wdl([score(q,white) for q in complete])])
    table('archives.tsv',('group','files','records','distinct_start_keys','unfinished','use',
                          'first_label_alphabetical','raw_W','raw_D','raw_L'),counts)
    for k,v in MIRRORS.items():
        assert Counter((ident(q),q['Result']) for q in merged[k])==Counter((ident(q),q['Result']) for q in merged[v])
    voids=[q for q in merged[CONF] if q['Termination'] in ('init_failure','wire_failure')]
    assert len(voids)==len(merged[REPL])==98
    assert Counter(map(ident,voids))==Counter(map(ident,merged[REPL]))
    merged[CONF]=[q for q in merged[CONF] if q not in voids]+merged[REPL]
    assert len(set(map(ident,merged[CONF])))==len(merged[CONF])==360
    return merged


def elo(s):
    return 400*math.log10(s/(1-s))


def outcome(pairs):
    n=len(pairs)
    hist=[pairs.count(i) for i in range(5)]
    frac=sum(pairs)/(4*n)
    # Compute the ordinary paired bootstrap distribution without Monte Carlo error.
    prob=np.array(hist,dtype=np.float64)/n
    dist=np.array([1.0])
    for _ in range(n):
        dist=np.convolve(dist,prob)
    assert abs(sum(dist)-1)<1e-10
    lo,hi=np.searchsorted(np.cumsum(dist),[.025,.975])/(4*n)
    return hist, [round(100*x,3) for x in (frac,lo,hi)], [round(elo(x),2) for x in (frac,lo,hi)]


def futility(hist,n):
    # Exact probability of finishing at <= 50% in a random subset of this fixed archive.
    # For each side of the histogram form all possible (games in pairs, margin, ways).
    def side(a,b):
        return [(u+v,u*2+v,math.comb(a,u)*math.comb(b,v))
                for u in range(a+1) for v in range(b+1) if u+v<=n]
    near=side(hist[0],hist[1])
    far=side(hist[4],hist[3])
    neutral=[math.comb(hist[2],k) for k in range(hist[2]+1)]
    fail=all_ways=0
    for u,loss,ways1 in near:
        for v,win,ways2 in far:
            k=n-u-v
            if 0<=k<len(neutral):
                count=ways1*ways2*neutral[k]
                all_ways+=count
                if win<=loss:fail+=count
    assert all_ways==math.comb(sum(hist),n)
    return round(fail/all_ways,7)


def main():
    data=sources()
    audit=json.loads(git('show',REF[PRIMARY]+':'+PREFIX+PRE+'product1024-match/opening-audit.json'))
    cp={r['fen']:r['cp'] for r in audit['audit'] if r['selected']}
    assert len(cp)==300 and min(map(abs,cp.values()))==50 and all(f.split()[1]=='w' for f in cp)
    rows=[]
    fast=[]
    starts={}
    long_pairs=[]
    pair_raw=[]
    totals=Counter()
    for group,name,trial,clock,reference in TRIALS:
        games=[q for q in data[group] if trial in participants(q)]
        assert len(set().union(*(participants(q) for q in games)))==2
        assert all(q.get('TimeControl',clock)==clock for q in games)
        if reference=='v9':assert all('v9' in participants(q) for q in games)
        by=defaultdict(dict)
        for q in games:
            d=by[q['FEN']]
            assert q['White'] not in d
            d[q['White']]=score(q,trial)
        assert all(len(d)==2 for d in by.values())
        starts[name]=set(by)
        totals[group]+=len(games)
        pts=[score(q,trial) for q in games]
        pairs=[sum(d.values()) for d in by.values()]
        hist,pcts,ratings=outcome(pairs)
        if group in NEXT:
            stage='match' if clock=='120+0.5' else 'both' if len(games)==600 else 'first'
            saved=json.loads(git('show',REF[PRIMARY]+':'+PREFIX+group+'/'+stage+'-result.json'))
            assert saved['pentanomial']==hist and saved['wdl']['all']==wdl(pts)
        for fen,d in by.items():
            pair_raw.append([name,fen,d[trial],next(x for k,x in d.items() if k!=trial),cp.get(fen,'')])
        rows.append([name,reference,clock,len(games),*wdl(pts),*pcts,*ratings,*hist,trial,group])
        if clock=='10+0.1' and len(games)>=300:
            assert set(by)<=set(cp)
            good=[score(q,trial) for q in games if (cp[q['FEN']]>0)==(q['White']==trial)]
            bad=[score(q,trial) for q in games if (cp[q['FEN']]>0)!=(q['White']==trial)]
            assert len(good)==len(bad)==len(by)
            fast.append([name,*wdl(good),*wdl(bad),*pair_effects(good,bad),futility(hist,100),futility(hist,150) if len(by)>150 else ''])
    assert all(len(data[group])==n for group,n in totals.items())
    assert not starts['product-fresh'].intersection(set().union(*(v for k,v in starts.items() if k!='product-fresh')))
    table('paired.tsv',('trial','fen','trial_white_halfpoints','trial_black_halfpoints','fast_audit_cp'),pair_raw)
    table('matches.tsv',('trial','reference','clock','games','W','D','L','score_pct','lo_pct','hi_pct','elo','lo','hi',
                         'pair0','pair0.5','pair1','pair1.5','pair2','pgn_trial','group'),rows)
    table('fast.tsv',('trial','fav_W','fav_D','fav_L','behind_W','behind_D','behind_L',
                      'extra_fav_wins','extra_upset_wins','p_stop100','p_stop150'),fast)
    table('overlap.tsv',('trial',*starts),[[k,*(len(s&t) for t in starts.values())] for k,s in starts.items()])
    print(len(rows),sum(totals.values()),len(set().union(*starts.values())),len(fast))


def pair_effects(good,bad):
    # Contrast both players as favourite and as defender, counting upsets negatively.
    x=good.count(2)-bad.count(0)
    y=bad.count(2)-good.count(0)
    assert x+y==sum(good+bad)-len(good+bad)
    return [x,y]


if __name__=='__main__':
    assert __debug__
    main()
