"""Price the reallocation without counting multiple overlapping diagnostic labels."""
from pathlib import Path
import csv,gzip,json,collections,hashlib

R=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(name):return json.loads((R/name).read_bytes())

def key(game):
    group,num=game.split('/')
    return group+'/'+str((int(num)+1)//2)

def score(x):
    w,d,l=x['wdl']
    assert w+d+l==1000
    return 2*w+d

def values(r,lookup):
    for k in ['gain','ply','changed','direction','expected']:
        r[k]=int(r[k])
    r['pair']=key(r['game'])
    r['earlier']=0
    if not r['changed']:
        assert r['gain']==0
        return
    t=lookup[str(r['ply'])]
    def at(u,cap):
        items=[x for x in t[u]['trace'] if x['nodes']<=cap]
        if not items:return None
        assert items[-1]['pv'][0]==u
        return score(items[-1])
    assert at(r['move'],10**12)-at(r['old'],10**12)==r['gain']
    a,b=[at(r[k],1000000) for k in ['move','old']]
    r['earlier']=a-b if a is not None and b is not None else None

def count(rows):
    d=collections.Counter()
    for r in rows:d[r['pair']]+=r['gain']
    total=sum(d.values())
    cuts=[(total-t)/2000 for t in d.values()]
    early=[x for x in rows if x['earlier'] is not None]
    return dict(n=len(rows),pairs=len(d),changed=sum(x['changed'] for x in rows),
        positive_pairs=sum(t>0 for t in d.values()),negative_pairs=sum(t<0 for t in d.values()),
        expected=total/2000,early_n=len(early),early=sum(x['earlier'] for x in early)/2000,
        strong_positive=sum(x['direction']==1 for x in rows),
        strong_negative=sum(x['direction']==-1 for x in rows),
        delete_one=[min(cuts),max(cuts)] if cuts else [])

def run():
    core=read('readout.json')
    schedule=read('targets.json')
    sample=set(schedule['pairs'])
    assert len(sample)==90
    bad={key(g) for g in core['mismatch']}
    bad.update(key(g) for g,k,role,cause in core['excluded'] if role=='funded')
    files=read('hashes.json')
    with (R/'decisions.tsv').open(newline='',encoding='utf8') as f:
        rows=list(csv.DictReader(f,delimiter='\t'))
    games=collections.defaultdict(list)
    for r in rows:games[r['game']].append(r)
    for game,rs in games.items():
        p=R/'raw'/(game.replace('/','-')+'-grade.json.gz')
        assert files[p.name]==sha(p)
        with gzip.open(p,'rb') as f:obj=json.load(f)
        assert obj['id']==game and obj['lock']==core['lock']
        for row in rs:values(row,obj['trace'])
    primary=[r for r in rows if r['group'] in ('funded','shorter')]
    assert all(r['pair'] in sample for r in primary)
    assert len(primary)==len({(r['game'],r['ply']) for r in primary})
    groups={k:count([r for r in rows if r['group']==k]) for k in sorted(core['groups'])}
    for k,rec in groups.items():
        x=core['groups'][k]['all']
        assert all(x[z]==rec[z] for z in ('n','expected'))
        assert x['changes']==rec['changed']
    whole=[r for r in primary if r['pair'] not in bad]
    result=dict(readout=sha(R/'readout.json'),rows=sha(R/'decisions.tsv'),groups=groups,
          sample_pairs=len(sample),uninterrupted_pairs=len(sample-bad),combined=count(primary),
          intact=count(whole),by_archive={name:count([r for r in primary if r['game'].startswith(name+'/')])
                                        for name in ['policy','runtime']})
    out=R/'sensitivity.json'
    encoded=(json.dumps(result,allow_nan=False,indent=2,sort_keys=True)+'\n').encode()
    if out.exists():assert out.read_bytes()==encoded
    else:
        with out.open('xb') as f:f.write(encoded)
    print('Funding and approximated cost',result['combined'])
    print('Intact openings',result['uninterrupted_pairs'],result['intact'])
if __name__=='__main__':run()
