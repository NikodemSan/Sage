"""Exploratory. Does a single extra iteration already find the move at the 3x limit?"""
import csv,gzip,json,collections,sys
from pathlib import Path
D=Path(__file__).resolve().parent
def read(name):return json.loads((D/name).read_bytes())
def raw(name,tag):
    with gzip.open(D/'raw'/(name.replace('/','-')+'-'+tag+'.json.gz')) as f:return json.load(f)

def count():
    with (D/'decisions.tsv').open(encoding='utf8',newline='') as f:
        rows=list(csv.DictReader(f,delimiter='\t'))
    jobs={j['id']:j for j in read('targets.json')['jobs']}
    tab={}
    changes=[]
    for r in rows:
        g=r['group']
        if g in ('guard','shorter'):continue
        name=r['game']
        log=raw(name,'replay')
        k=int(r['ply'])
        point,=[x for x in jobs[name]['points'] if x['ply']==k]
        event,=[x for x in log['prefix'] if x['ply']==k]
        original=event['original']
        more=event['alternatives'][str(point['cap' if g=='funded' else 'triple'])]
        before=len(original['seq'])
        assert before==int(r['depth']) and more['seq'][:before]==original['seq']
        assert more['result']['move']==r['move'] and original['result']['move']==r['old']
        key='partial'
        if len(more['seq'])>before:
            m,s,n,f=more['seq'][before]
            key='complete'
        else:
            m,n=r['move'],more['result']['nodes']
        extra=tab.setdefault(g,collections.Counter())
        extra[key]+=1
        extra['extra_at_limit']+=more['result']['nodes']-original['result']['nodes']
        extra['extra_at_first']+=n-original['result']['nodes']
        if m!=r['old']:extra['first_changes']+=1
        if r['move']!=r['old']:extra['final_changes']+=1
        if m==r['move'] and m!=r['old']:
            extra['same_change']+=1
            extra['shared_gain']+=int(r['gain'])
        if m not in (r['old'],r['move']):extra['other_choice']+=1
        if int(r['direction']):
            changes.append(dict(game=name,ply=k,group=g,score=[int(r['previous']),int(r['current'])],
                original=r['old'],first=m,final=r['move'],first_factor=round(n/original['result']['nodes'],3),
                before_depth=before,after_depth=int(r['d2']),gain=int(r['gain'])/2000))
    data={'counts':tab,'large':changes}
    for g,t in tab.items():print(g,dict(t))
    for x in changes:print(x)
    encoded=(json.dumps(data,allow_nan=False,sort_keys=True,indent=2)+'\n').encode()
    path=D/'first.json'
    if path.exists():assert path.read_bytes()==encoded
    else:
        with path.open('xb') as f:f.write(encoded)
if __name__=='__main__':count()
