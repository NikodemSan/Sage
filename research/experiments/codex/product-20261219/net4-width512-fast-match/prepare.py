from pathlib import Path
import hashlib,shutil,json
R=Path(__file__).resolve().parent
D=R.parent/'net4-width512-match'
F=R.parent/'net4-width512-fast'
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
plan=json.loads((D/'evidence/plan.json').read_bytes())
assert sha(D/'evidence/plan.json')=='4d426a72ca1312e50554cd6e035f8c5b64127186d2234a5b9fc1c9f702de216d'
for f,h in plan['harness'].items():assert sha(D/f)==h
m=json.loads((F/'summary.json').read_bytes())
assert min(m['byPass'])>0 and m['speedPercent']>=5 and m['ci'][0]>0
for f,h in json.loads((F/'sha256.json').read_bytes()).items():assert sha(F/f)==h
for f in ('opening-audit.json','openings.py','launch_check.py','select_starts.py'):shutil.copyfile(D/f,R/f)
shutil.copytree(D/'assessment',R/'assessment')
for f in ['inputs.json','summary.json','sha256.json']:shutil.copyfile(F/f,R/'assessment'/('speed-'+f))
s=(D/'runner.py').read_text(encoding='utf8')
s=s.replace('Frozen paired-color 812M x4 versus 203M x4 trial.', 'Frozen paired-color 512 search speed trial.')
s=s.replace('net4-data-rebuild/fast/run/epoch-4.npz','net4-width512/fast/run-4/epoch-4.npz')
s=s.replace('CHANGED = ("weights.npz",)','CHANGED = ("zboard.py","zsearch.py")')
s=s.replace('    fingerprints =', '''    fast=ROOT.parent/"net4-width512-fast"
    speed=read_json(ROOT/"assessment/speed-sha256.json")
    for tag,arm in (("k8","control"),("fast","wide512")):
        for file in ("zboard.py","zeval.py","zsearch.py","sl_spec.py","agent.py","zengine.py","weights.npz"):
            src=fast/tag/file
            assert sha(src)==speed[tag+"/"+file]
            dst=paths[arm]/file
            if tag=="fast" and file in CHANGED:
                shutil.copyfile(src,dst)
            elif file.endswith(".py"):
                assert dst.read_text(encoding="utf8")==src.read_text(encoding="utf8")
            else:
                assert sha(src)==sha(dst)
    fingerprints =''')
s=s.replace("('control','epoch4')","('control','h512_812m')").replace('"SUMMARY.json")}', '"SUMMARY.json","speed-inputs.json","speed-summary.json","speed-sha256.json")}')
s=s.replace('Does the 512-wide 812M four-pass model beat the 256-wide 203M four-pass model at 10+0.1?', 'Does 512 with incremental pawn key and occupancy beat the original 512 at 10+0.1?')
s=s.replace('"launch_check.py", "MATCH.md"','"launch_check.py", "MATCH.md", "prepare.py", "recount.py"')
(R/'runner.py').write_text(s.replace('wide512','fast512'),encoding='utf8')
s=(D/'referee.py').read_text(encoding='utf8')
s=s.replace('e6ddee59172260668b4bb16c4a2ec58bb2e718eb93fb973739431511354b3194',sha(F/'fast/weights.npz'))
s=s.replace('Sage 512 812M x4 versus 256 203M x4','Sage 512 speed package vs standard 512')
s=s.replace('    assert network in NETWORKS.values()', '''    import zboard,zsearch
    tag=directory.name
    assert tag in NETWORKS and network==NETWORKS[tag]
    for module in (agent,zboard,zsearch,zeval):
        assert Path(module.__file__).resolve().parent==directory.resolve()
    assert hasattr(zboard,'ST_OCCUPANCY')==(tag=='wide512')
    assert hasattr(zboard,'ST_PAWN_KEY')==(tag=='wide512')''')
s=s.replace('512 if network==NETWORKS["wide512"] else 256','512')
(R/'referee.py').write_text(s.replace('wide512','fast512'),encoding='utf8')
s=(D/'recount_stage2.py').read_text(encoding='utf8')
s=s.replace("=='4d426a72ca1312e50554cd6e035f8c5b64127186d2234a5b9fc1c9f702de216d'","==read(D/'launch-verification.json')['plan_sha256']")
s=s.replace("for path,files in","assert sorted(k for k,h in p['files']['control'].items() if p['files']['wide512'][k]!=h)==['zboard.py','zsearch.py']\nfor path,files in")
(R/'recount.py').write_text(s.replace('wide512','fast512'),encoding='utf8')
