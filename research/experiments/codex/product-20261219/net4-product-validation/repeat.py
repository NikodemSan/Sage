"""Prepare (only) an independent, complete competition-clock test of T21's winning build."""
from pathlib import Path
import hashlib,json,sys,subprocess
P=Path(__file__).resolve().parent
D=P.parent
H=D/'net4-width512-trials'
A=D/'net4-product1024-confirmation'
T=D/'net4-product1024-independent'
G=D/'net4-product1024-recovery'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def j(p):return json.loads(p.read_bytes())

def main():
    assert __debug__ and not T.exists()
    assert sha(A/'spec.json')=='bd42330d8de20e9e7b22e67081deb108d6dee707b8355c38726e8d8d2fcb999f'
    assert sha(A/'pins.json')=='b3f908445132810557f1df03a88af33c7ead370711eb2d07b0cf346fc46b6edc'
    assert sha(H/'configure.py')=='d654be20099320d2282259c9722c0dc5e877084a8db728e208bafb6f5844215f'
    assert sha(H/'assemble.py')=='da2b2bcf3859561a224f00d79b0f25ca66ebc7a046817a7f8d3fb9763c7bd8e9'
    assert sha(D/'net4-product1024-match/postmatch-sha256.json')=='0e28b32e9b0eca7004a963019e887a6a04ce83dd208d61538e31b81cc02754ac'
    for name,h in j(P/'sha256.json').items():assert sha(P/name)==h,name
    assert j(P/'verified.json')['confirmation']['selected']==180
    sys.path[:0]=[str(G),str(H)]
    import concluded,configure
    concluded.complete()
    assert not j(G/'combined.json')['usable_as_strength_screen']
    original=j(A/'evidence/plan.json')
    pins=j(A/'pins.json')
    spec=j(A/'spec.json')
    assert spec['pairs']==180 and spec['clock']=='120+0.5'
    for arm in pins:
        assert all(sha(D/spec['arms'][arm]['path']/f)==v for f,v in pins[arm].items())
        assert all(sha(A/'engines'/arm/f)==v for f,v in original['files'][arm].items())
    spec['panel']=P.name+'/confirmation'
    spec['event']='Sage Product 1024 vs 512 independent TWIC 1603 1604'
    plan=(P/'INDEPENDENT.md').read_text(encoding='utf8')
    files=[('panel-'+f,P.name+'/'+f) for f in ('PLAN.md','verified.json','sha256.json','sources.json','repeat.py')]
    files.extend([('original-'+f,A.name+'/'+f) for f in ('spec.json','pins.json','MATCH.md')])
    files.append(('prior-recovery.json',G.name+'/combined.json'))
    configure.create(T.name,spec,plan,files)
    assert j(T/'pins.json')==pins
    subprocess.run([sys.executable,'-B','referee.py'],cwd=T,check=True)
    subprocess.run([sys.executable,'-B','runner.py','freeze','engines','evidence'],cwd=T,check=True)
    frozen=j(T/'evidence/plan.json')
    assert all(original[k]==frozen[k] for k in ('weights','files','timing','dependencies','threads','import_limit_ms','lanes','games_planned','openings_count','referee'))
    assert frozen['games_planned']==360
    assert not {g['fen'] for lane in original['schedule'].values() for g in lane} & {g['fen'] for lane in frozen['schedule'].values() for g in lane}
    print('Independent schedule only',sha(T/'evidence/plan.json'))
if __name__=='__main__':main()
