from analyze import *
import shutil,subprocess,sys,tempfile
def keep(path):
    return path.is_file() and not set(path.relative_to(R).parts)&{'cache','engines','__pycache__'} and path.suffix in {'.json','.md','.py','.npz','.txt'} and path.name!='manifest.json'
def inventory():
    return {f.relative_to(R).as_posix():sha(f) for f in sorted(R.rglob('*')) if keep(f)}
if __name__=='__main__':
    if (R/'manifest.json').exists():assert read('manifest.json')==inventory()
    targets={'census.json','summary.json','models.json','validation.json','overlap.json','followup.json','matched/summary.json','matched/cost/summary.json'}
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder)
        for f in inventory():
            if f in targets:continue
            path=root/f
            path.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(R/f,path)
        for file in ['verify.py','analyze.py','followup.py','overlap.py','matched/analyze.py','matched/cost/analyze.py']:
            subprocess.run([sys.executable,'-B',str(root/file)],cwd=(root/file).parent,check=True,stdout=subprocess.DEVNULL)
        for path in sorted(targets):
            assert read(path)==read(root/path),path
            print('verified',path)
