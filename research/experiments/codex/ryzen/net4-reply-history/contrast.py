from analyze import *
def contrast(extended):
    x=read(W/('extended.json' if extended else 'results.json'))['live']
    s=read(W/'profiles.json')
    out={}
    for label in ['archive','controls','TWIC','all']:
        rows=[k for k,r in s.items() if label==r['group'] or label=='archive' and r['group'] in ['primary','extra'] or label=='all']
        r={}
        for n in policies:
            data=[x[k][n] for k in rows]
            r[n]=dict(depth=sum(t['depth'] for t in data),deeper=sum(t['depth']>0 for t in data),shallower=sum(t['depth']<0 for t in data),
                      partialDifferent=[k for k in rows if x[k][n]['partial'] and x[k][n]['move']!=x[k][n]['lastComplete']],
                      threshold={str(j):[sum(min(t['delta'])>=j for t in data),sum(max(t['delta'])<=-j for t in data)] for j in [20,40,60,80]},
                      gainsBeyondDepth=[],largeChanges=[])
            for k in rows:
                t=x[k][n]
                if not (t['gain'] or t['loss']):continue
                base=read(W/f'raw/live-{k}.json')['results']['base']
                d=base['depth']+t['depth']
                same=base['calls'][d-1]['move'] if d<=base['depth'] else None
                if t['gain'] and same and t['move']!=same:r[n]['gainsBeyondDepth'].append(k)
                grade=read(W/f'raw/compare-{k}.json')['scores'] if (W/f'raw/compare-{k}.json').exists() else {}
                path=W/f'raw/more-{k}.json'
                if extended and path.exists():grade.update(read(path)['scores'])
                r[n]['largeChanges'].append([k,t['partial'],t['depth'],*[ [grade[m][j]['cp'] for j in ['20','22']] for m in [base['move'],t['move']]]])
        diff={k:[a-b for a,b in zip(x[k]['near']['delta'],x[k]['first']['delta'])] for k in rows if x[k]['near']['move']!=x[k]['first']['move']}
        r['direct']=dict(diff=diff,wins=[k for k,t in diff.items() if min(t)>=40],losses=[k for k,t in diff.items() if max(t)<=-40],
            clipped=[sum(max(-100,min(100,t[j])) for t in diff.values()) for j in range(2)])
        out[label]=r
    return out
if __name__=='__main__':
    print(contrast(True)['TWIC'])
    write(W/'contrast.json',dict(capped=contrast(False),extended=contrast(True)))

