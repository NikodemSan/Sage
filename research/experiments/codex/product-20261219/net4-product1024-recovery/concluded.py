"""Prove the two jobs finished before using the machine for independent work.

There is no claim that the original confirmation succeeded. The two checks validate
a scheduling and provenance dependency, never a score or a promotion.
"""
from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parent
E=R.parent/'net4-product1024-confirmation/evidence'
T=R/'evidence'
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def complete():
    assert __debug__
    assert read(E/'job-status.json')['status']=='failed'
    assert read(T/'job-status.json')['status']=='verified','Wait for technical supplement to finish'
    a,b=read(R/'original/SUMMARY.json'),read(T/'SUMMARY.json')
    assert not a['usable_as_strength_screen'] and not b['usable_as_strength_screen']
    assert a['games']==360 and a['terminations']['wire_failure']==6 and a['terminations']['init_failure']==92
    assert b['games']==98 and b['technical_checks_passed'] and b['fragment_only']
    x=read(R/'combined.json')
    assert x['original_status']=='failed' and x['supplement_status']=='verified'
    assert x['replay_verified'] and not x['usable_as_strength_screen']
    assert x['original_plan']==a['plan_sha256']==sha(E/'plan.json')=='37d945f51baeadf04d062b00e4ad4867f071394e910d6d94ee25476e5690432d'
    assert x['supplement_plan']==b['plan_sha256']==sha(T/'plan.json')=='87df5cb93487dd1c6c3ce9e63e93bdcea1e47e8354c61fe1bc1f31e54289b69b'
    assert read(E/'plan.json')['files']==read(T/'plan.json')['files']
    assert x['groups']['original']['n']==262 and x['groups']['supplement']['n']==98
    assert x['blocks']['all']['n']==360 and x['blocks']['all']['n_pairs']==180
    assert all(sha(R/f)==d for f,d in x['hashes'].items())
    files=[Path(__file__),E/'job-status.json',E/'plan.json',R/'original/SUMMARY.json',
           R/'original/audit.json',T/'job-status.json',T/'SUMMARY.json',T/'plan.json',R/'combined.json']
    return {f.relative_to(R.parent).as_posix():sha(f) for f in files}
if __name__=='__main__':print(json.dumps(complete(),indent=1))
