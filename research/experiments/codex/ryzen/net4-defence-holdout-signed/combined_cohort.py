"""Freeze signed-hash repairs and the first oracle-free reply-depth candidate."""
from collections import Counter
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
FIRST=ROOT.parent/'net4-defence-holdout'
PREVIOUS=ROOT.parent/'net4-v9-reply-access'
sys.path.insert(1,str(FIRST))
sys.path.insert(1,str(PREVIOUS))
import cohort as holdout
import scout
from scout import chess,read,sha,write

SOURCES={**scout.ARCHIVES,'selfplay':holdout.SOURCE}


def games():
    results={a:scout.games(a) for a in scout.ARCHIVES}
    results['selfplay']=holdout.games()
    return results


def freeze():
    original=read(PREVIOUS/'cases.json')['cases']
    initial=read(FIRST/'cases.json')['cases']
    # These are all legacy controls with the sign found to defeat mixed equality.
    corrections=[7,8,11,13,16,18,20,22]
    groups=[]
    for directory,cohort,selected in ((PREVIOUS,original,[*range(7),*corrections]),
                                      (FIRST,initial,list(range(len(initial))))):
        for index in selected:
            groups.append((directory.name,index,cohort[index]))
    selection=[dict(source=source,index=i,archive=case['archive'],round=case['round'],control=case['control'])
               for source,i,case in groups]
    assert Counter(r['archive'] for r in selection)=={'selfplay':11,'earlier':7,'fresh':8}
    archive_plans={a:sha(p/'plan.json') for a,p in SOURCES.items()}
    assert read(SOURCES['fresh']/'plan.json')['files']['pin']==read(SOURCES['selfplay']/'plan.json')['files']['pin']
    write(ROOT/'combined-plan.json',dict(sources=archive_plans, selection=selection,
          original_cases=sha(PREVIOUS/'cases.json'),holdout_cases=sha(FIRST/'cases.json'),
          candidate='At ply 1 in PV nodes outside check, cap LMR for quiet replies at two plies. Sage uses no external reply.',
          gate='Recommend a runtime check only with at least one independently graded holdout improvement, replication in discovery, no control regression of 30 cp at either score pair, and no broad loss of completed depth.'))
    write(ROOT/'cases.json',dict(plan=sha(ROOT/'combined-plan.json'),
          cases=[{**case,'source_index':i,'source_experiment':source} for source,i,case in groups]))


if __name__=='__main__':
    freeze()
