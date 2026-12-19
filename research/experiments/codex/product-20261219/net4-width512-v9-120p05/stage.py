"""Stage the exact engine files without importing either engine."""
import hashlib,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parent
CURRENT=ROOT.parent/'net4-width512-120p05'
OLD=ROOT.parent/'net4-epoch4-v9-120p05'
PIN='2b68c519d7e3e53c1b2381ec3dadc7789ed9197663af7265e742d88e00d417fc'
V9PIN='d267d85cbfd33da71c502b451d6092834e498a8cf547c322440106a6ff75c159'
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def stage():
    bundle={}
    for name,folder,pin in [('wide512',CURRENT,PIN),('v9',OLD,V9PIN)]:
        plan=folder/'evidence/plan.json'
        assert sha(plan)==pin
        p=json.loads(plan.read_bytes())
        files=p['files'][name]
        bundle[name]=dict(files=files,source=p['source'],plan=pin)
        size=0
        for relative,h in files.items():
            assert not Path(relative).is_absolute() and '..' not in Path(relative).parts
            src=folder/'engines'/name/relative
            dst=ROOT/'engines'/name/relative
            assert sha(src)==h
            dst.parent.mkdir(parents=True,exist_ok=True)
            if not dst.exists(): shutil.copyfile(src,dst)
            assert sha(dst)==h
            size+=dst.stat().st_size
        print(name,len(files),size,'bytes')
        if name=='wide512': assert size<50000000
    lock=ROOT/'builds.json'
    if lock.exists(): assert json.loads(lock.read_bytes())==bundle
    else: lock.write_text(json.dumps(bundle,indent=2,sort_keys=True))
if __name__=='__main__': stage()
