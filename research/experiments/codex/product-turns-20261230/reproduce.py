"""Regenerate both JSON outputs in an empty sibling, then verify the recorded bytes by value."""
from pathlib import Path
import hashlib,json,shutil,subprocess,tempfile
R=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_bytes())
def main():
    assert __debug__
    lock=read(R/'lock.json')['scripts']
    with tempfile.TemporaryDirectory(prefix='turns-check-',dir=R.parent) as tmp:
        ws=Path(tmp)
        for n in ('select.mjs','sources.json','targets.json','counts.json'):
            assert hashlib.sha256((R/n).read_bytes()).hexdigest()==lock[n]
        for n in ('select.mjs','sources.json'):shutil.copyfile(R/n,ws/n)
        subprocess.run(['node','select.mjs'],cwd=ws,check=True)
        for n in ('counts.json','targets.json'):assert read(R/n)==read(ws/n)
    print('Verified both saved JSON documents including every scheduled cap')
if __name__=='__main__':main()
