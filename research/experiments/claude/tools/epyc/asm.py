import os,sys,tempfile,re,collections
os.environ["NUMBA_CACHE_DIR"]=tempfile.mkdtemp()
d=os.path.abspath(sys.argv[1]); sys.path.insert(0,d); os.chdir(d)
import zeval as ze, zsearch as zs
fn=getattr(ze,sys.argv[2]) if hasattr(ze,sys.argv[2]) else getattr(zs,sys.argv[2])
sig=list(fn.overloads.keys())[0]
asm=fn.inspect_asm(sig)
open(f"/tmp/asm_{sys.argv[2]}.s","w").write(asm)
lines=[l for l in asm.splitlines() if l.startswith('\t') and not l.strip().startswith('.')]
c=collections.Counter()
for l in lines:
    if 'zmm' in l: c['zmm']+=1
    elif 'ymm' in l: c['ymm']+=1
    elif 'xmm' in l: c['xmm']+=1
    c['total']+=1
print(sys.argv[2], dict(c))
ops=collections.Counter(l.split()[0] for l in lines)
print(ops.most_common(40))
