"""Compare one-unit WDL offsets with exact draw expectations, leaving raw data intact."""
from inventory import read, R, sha, store
from collections import Counter
def analyze():
    valid=read(R/'verified.json')
    assert sha(R/'decisions.json')==valid['sha'] and sha(R/'short-audit.json')==valid['short']
    data={(r['round'],r['decision']['ply']):r for r in read(R/'decisions.json')}
    corrections=Counter()
    for r in read(R/'short-audit.json')['rows']:
        last=r['last']
        s=last['wdl'][0]-last['wdl'][2]
        assert last['cp']==0 and abs(s)<=1
        if r['forced'] is None:continue
        key=r['round'],r['ply'],'first' if r['mode']=='scan' else 'second'
        corrections[key]+=s if r['played'] else -s
    counts=Counter()
    changes=[]
    for (n,p,stage),fix in corrections.items():
        row=data[n,p];a=row[stage]
        expected=a['delta2k']+fix
        flag=expected>=160 or a['cp']>=40
        strong=expected>=160 and a['cp']>=20
        counts['paired_checks']+=1
        counts['adjusted']+=bool(fix)
        counts['flag_changes']+=flag!=a['flag']
        counts['strong_changes']+=strong!=a['strong']
        if strong!=a['strong'] or flag!=a['flag']:
            changes.append(dict(round=n,ply=p,stage=stage,original=a['delta2k'],adjusted=expected))
    print(counts,changes)
    store(R/'draw-sensitivity.json',dict(counts=counts,changes=changes,verified=sha(R/'verified.json'),script=sha(R/'draw_sensitivity.py')))
if __name__=='__main__':analyze()
