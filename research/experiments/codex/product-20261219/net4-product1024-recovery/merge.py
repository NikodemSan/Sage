"""Join records with session provenance after independently replaying every logged ply."""
from replay import check_original,replay,T,S,E,F,R,O,read,sha,REC,ORIG,derive
from original import save
from estimates import analysis
from resume import summary
from runner import validate
from collections import Counter
import sys,json
def finish():
    assert __debug__
    assert read(T/'job-status.json')['status']=='verified'
    assert read(E/'job-status.json')['status']=='failed'
    assert sha(T/'plan.json')==REC==read(T/'launch-verification.json')['plan_sha256']
    p=derive()
    assert p==validate(S,T)[0]
    audit={r['fen']:r for r in read(R/'opening-audit.json')['audit'] if r['selected']}
    fragment=summary(p)
    assert json.loads(json.dumps(fragment))==read(T/'SUMMARY.json')
    assert fragment['technical_checks_passed']
    old=read(O/'plan.json')
    first=check_original()
    games=[]
    for k in p['lanes']:
        last=replay(T,T,'supplement',p,k,len(p['schedule'][str(k)]))
        for row,orig in zip(first[k]+last,old['schedule'][str(k)],strict=True):
            assert all(row[x]==v for x,v in orig.items())
            games.append(row)
    assert len(games)==360 and {g['round'] for g in games}==set(range(1,361))
    result=analysis(games,audit)
    assert result['groups']['original']['wdl']==[22,231,9]
    assert result['groups']['supplement']['wdl']==[fragment['trial_wdl'].get(m,0) for m in ('win','draw','loss')]
    def preserve(k,r):
        dest=R/k
        if not dest.exists():save(dest,r)
        assert read(dest)==json.loads(json.dumps(r))
    preserve('rounds.json',sorted(games,key=lambda g:g['round']))
    result.update(original_status='failed',supplement_status='verified',replay_verified=True,
                evidence_type='descriptive recovery only',usable_as_strength_screen=False,
                original_plan=ORIG,supplement_plan=REC,original_report=read(O/'SUMMARY.json')['trial_wdl'],
                hashes={n:sha(R/n) for n in ['rounds.json','replay.py','estimates.py','merge.py','evidence/SUMMARY.json','evidence/launch-verification.json','original/audit.json']})
    preserve('combined.json',result)
    print(result['blocks'],result['terms'],result['eco_95'])
    print(result['groups'],result['extremes'])
    print('Combined digest',sha(R/'combined.json'))
if __name__=='__main__':finish()
