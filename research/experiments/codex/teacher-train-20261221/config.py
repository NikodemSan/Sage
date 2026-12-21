"""Shared inputs for two matched continuations. All generated raw data stays local."""
from pathlib import Path
import hashlib
import os
import sys
import json

if not __debug__:
    raise RuntimeError('Checks require assertions')
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ[k]='1'
for k in list(os.environ):
    if k.startswith('SAGE_'):
        os.environ.pop(k)
os.environ['SAGE_NUMBA_CACHE']='0'
sys.dont_write_bytecode=True
R=Path(__file__).resolve().parent
D=R.parent
A=D/'net4-teacher-audit'
AREA=R/'private'
PIN={
 'paths.py':'549caafa31ec9600c7a29abe04c5310e80734448f4734985ecb1d8845293afbf',
 'acquire.py':'6788ae2aee54983c2397cc14a0711294de3a5b485004f56b677d3f95681fd32c',
 'panel.py':'c098a71f654956d1d7bc84c9de5290016f3119ab8bdbe58ac4bf803085ab9466',
 'ranges.json':'cb4caf07f3de75df6a737713c4114c8b38dedb605d016d79d82ce7d3893bb8e6',
 'legacy_keys.json':'05b3170210470245ae063fe7c83bad0d58663100cc8150da724cf8176a5a47d5',
 'scores.csv':'9e2e62535d5f7c832459151b3d63bc89f55e9ecc34b8d9741f21989c52356f62',
 'private/quarantine.json':'a2a5b8af12fed38565c5cd596b966c893271f15492358f62cc1d79e76f694a4a',
 'private/panel.json':'bb043823ebb38da76b0acc3edbe3d55ef6a1b6cb73894e75b24bba3c064cf2ab',
 'results.json':'8af8cf48160302000142f14b59baa45c21fb95410861d5cede6dd7c2a020c7b7'}
for name,h in PIN.items():
    assert hashlib.sha256((A/name).read_bytes()).hexdigest()==h,name
sys.path.insert(0,str(A))
from paths import checked,read,put,sha,MODEL,BASE,OLD,WEIGHTS,binary_format,MANIFEST,PROBE
assert D==MODEL.parent
scores=read(A/'results.json')
assert all(x['passes'] for x in scores.values())
ARMS=('original','t80')
SCALE={'original':.32,'t80':.32*scores['t80']['multiplier']/scores['original']['multiplier']}
SEED=21122622
CAP=950000
QUOTA=704512
REPLAY=8192
GROUP=1032
STEPS=3096
COUNT=36*QUOTA
assert COUNT==STEPS*REPLAY and COUNT==25362432
ADAM='61bae954b36dac46b17133fb7816569181127269c62f740a289d554039a1075a'
BLOCKS='5256dccedf624f20adfc0dffb43d250416ab59d575b7d1b1f42b1dbe15a9a91d'
RUN=MODEL/'fast/run-4'
VALUE=D/'net4-product-value'


def check_inputs():
    checked(RUN/'epoch-4.npz',WEIGHTS)
    checked(RUN/'resume.pt',ADAM)
    checked(MODEL/'fast/blocks.json',BLOCKS)
    checked(OLD/'data/manifest.json',MANIFEST)
    checked(BASE/'probe.exe',PROBE)
    checked(VALUE/'rank.py','b5f66e4aeab3c9c946a1bd6eaa35aaef9d5f086c3f19878c973b790f5fc4a24e')
    checked(VALUE/'recipe.py','259e675688cdf8d6944f51cbd0ccb1ebe23ee44bdb23b920dcdcd42e3556b8ae')
