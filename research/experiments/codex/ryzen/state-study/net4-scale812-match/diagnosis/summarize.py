from verify import *
from collections import Counter
def summarize():
    sha=lambda f:hashlib.sha256(Path(f).read_bytes()).hexdigest()
    assert sha('../evidence/plan.json')=='b2ae4b30d9d07b2f5547bb0d1d18717d8c2ad7b986a01de55ae7a637649f1e90'
    for lane in json.load(open('../evidence/SUMMARY.json'))['lanes']:
        for name,h in lane['hashes'].items():assert sha(f"../evidence/cpu{lane['cpu']}/{name}")==h
    for arm,h in [('scale812','9e1c1eb0c2ecd174b3b38571e4be5d815ce6d707798af309b3e3913533beedc4'),('control','e6ddee59172260668b4bb16c4a2ec58bb2e718eb93fb973739431511354b3194')]:
        assert sha(f'../engines/{arm}/weights.npz')==h
    assert len(read('scout'))==11547 and len(read('anchor'))==114
    warm=read('warm');cold=read('cold');split=read('split')
    assert len(cold)==72 and len(split)==20 and all(r['exact'] for r in warm)
    print(len(warm),'exact replays',len(cold),'cold probes',len(split),'state probes')
    audit=read('final')+read('more')+read('last')
    report=[]
    for c in [x for x in json.load(open('targets.json')) if x['stable']]+json.load(open('drawn.json')):
        same=lambda r:r['id']==c['id'] and r['p']==c['p']
        b=board(c)
        san=lambda u:b.san(b.parse_uci(u))
        picks={'played':c['played']}
        if 'match' in c:
            picks['fresh'],=[r['u'] for r in read('drawn') if same(r)]
        else:
            w,=[r for r in warm if same(r) and r['arm']==c['arm']]
            assert w['base']['u']==c['played']
            picks['triple']=w['triple']['u']
            for r in filter(same,cold):
                picks['fresh' if r['arm']==c['arm'] and r['m']==1 else 'fresh3' if r['arm']==c['arm'] else 'swap'+str(r['m'])]=r['u']
            for r in filter(same,split):picks[r['tag']]=r['u']
        sc={san(m):v[-1]['cp']*c['sign'] for r in filter(same,audit) for m,v in r['moves'].items()}
        moves={k:san(u) for k,u in picks.items()}
        delta={k:sc[u]-sc[moves['played']] if u!=moves['played'] else 0 for k,u in moves.items()}
        rec=dict(id=c['id'],p=c['p'],arm=c['arm'],men=c['men'],draw_control='match' in c,game_lost=c.get('lost',False),scores=sc,choices=moves,change=delta)
        report.append(rec)
        print(c['id'],c['p'],c['arm'],sc,' '.join(k+'='+str(v) for k,v in delta.items() if k not in ('played','original')))
    for group in [report[:10],report[10:]]:
        for k in group[0]['choices']:
            x=[r['change'][k] for r in group if k in r['change']]
            print(k,len(x),sum(i>=70 for i in x),sum(i<=-70 for i in x),sum(i!=0 for i in x))
    with open('decisions.json','w') as f:json.dump(report,f,indent=1)
if __name__=='__main__':summarize()
