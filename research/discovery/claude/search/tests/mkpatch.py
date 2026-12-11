"""usage: mkpatch.py NAME file:old=>new ...   (python-literal replacement specs in a .py spec file)"""
import sys, os, shutil
src = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def make(name, repls):
    d = os.path.join(src, 'variants', name)
    os.makedirs(d, exist_ok=True)
    for f in ['agent.py','sl_spec.py','weights.npz','zboard.py','zengine.py','zeval.py','zsearch.py']:
        shutil.copy(os.path.join(src, f), d)
    for fn, old, new in repls:
        p = os.path.join(d, fn); s = open(p).read()
        assert s.count(old) >= 1, (fn, old)
        s = s.replace(old, new)
        open(p, 'w').write(s)
    return d
