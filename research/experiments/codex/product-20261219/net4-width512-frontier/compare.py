from analyse import *
def get(tag):
    r=[json.loads(line) for line in (R/(tag+'.jsonl')).read_text().splitlines()]
    assert [a['fen'] for a in r]==fs[48:] and all(len(a['it'])==4 for a in r)
    return r
original=get('probe')
ab={}
for tag in ['probe','pv','nolmp']:
    pr=get(tag)
    # The initial all-d1 parity guard failed. Checking moves extend to depth one again.
    changed=[(a,b) for a,b in zip(original,pr) if a['it'][0]!=b['it'][0]]
    for a,b in changed:
        board=chess.Board(a['fen'])
        assert any(board.gives_check(m) for m in board.legal_moves)
    ab[tag]={'d1_changed':len(changed),'d1_score_change':sum(a['it'][0]['score_cp']!=b['it'][0]['score_cp'] for a,b in changed)}
    for dep in range(4):
        def arr(p,k):return np.array([r['it'][dep][k] for r in p]).reshape(-1,2)
        v=arr(pr,'score_cp')
        z=arr(original,'score_cp')
        a=ab[tag][dep+1]=dict(nodes=int(arr(pr,'nodes').sum()),nodeRatio=float(arr(pr,'nodes').sum()/arr(original,'nodes').sum()))
        for label,y,m in [('30k',y1,inside(y1)),('120k',y2,inside(y2)),('big',y2,big)]:
            a[label]=dict(bias=measure((v-y).mean(axis=1),m),mae=measure(abs(v-y).mean(axis=1),m),regret=measure(cost(v,y),m),
                delta=measure(cost(v,y)-cost(z,y),m),changeVsStatic=measure(cost(v,y)-cost(x['512'],y),m),
                large=int(((v[m]-y[m])>=200).sum()))
        q=a['120k']
        print(tag,dep+1,round(a['nodeRatio'],2),*[q[t][0] for t in ['bias','mae','regret']],q['delta'],q['large'],a['30k']['delta'])
(R/'ablation.json').write_text(json.dumps(ab,indent=2))
(R/'sha256.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in R.iterdir() if p.suffix in ('.py','.json','.jsonl','.md') and p.name!='sha256.json'},indent=2))
