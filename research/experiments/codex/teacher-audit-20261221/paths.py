"""Local sources for the independent teacher audit. Never write in previous experiments."""
from pathlib import Path
import hashlib
import json
import os
import sys

for var in ('OMP_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS','OPENBLAS_NUM_THREADS'):
    os.environ[var]='1'
if not __debug__:
    raise RuntimeError('Checks require assertions')
ROOT=Path(__file__).resolve().parent
D=ROOT.parent
AREA=ROOT/'private'
OLD=D/'net4-scale812'
BASE=D/'net4-data-rebuild'
MODEL=D/'net4-product1024'
NAMES=['data_pv-2_diff-100_nodes-5000','multinet_pv-2_diff-100_nodes-5000',
       'nodes5000pv2_UHO','test80-2022-08-aug-16tb7p.v6-dd.min']
REV='1e095a758c630bc58d0b6dac4da44fcd38ac89c2'
MANIFEST='da9eab5778a918329345942b50718a91c6bd5483861ebd724af333bc7db3bea0'
META='294f9a7733b9e3ecb7e7dae92e1ece54f89641c59a431e1fa21587453ab3fa4d'
PROBE='f1c867c95ab9fd53e0bf297a43b07be30384853862419fbc91651cf674f900e0'
WEIGHTS='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
SF='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
FISH=D/'net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe'

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def checked(path,h):
    assert sha(path)==h,path.name
    return path


def read(path):
    return json.loads(path.read_bytes())


def put(path,obj):
    b=(json.dumps(obj,sort_keys=True,ensure_ascii=True,allow_nan=False,indent=2)+'\n').encode()
    if path.exists():
        assert path.read_bytes()==b,path.name
    else:
        tmp=path.with_suffix(path.suffix+'.partial')
        tmp.write_bytes(b)
        tmp.rename(path)


def summary():
    meta=read(checked(OLD/'master-binpacks.json',META))
    assert meta['sha']==REV
    return {v['rfilename'][:-8]:v for v in meta['siblings'] if v['rfilename'].endswith('.binpack')}


def binary_format():
    import numpy as np
    return np.dtype([('key','<u8'),('pcs','<u2',32),('score','<i2'),('ply','<u2'),
                     ('kings','u1',2),('stm','u1'),('result','i1')])


def pinned_tools():
    checked(FISH,SF)
    checked(BASE/'probe.cpp','ecef36406f6baa271a6e9477ed74944f70f5fd24f500b03c0ec67fce9d452ce4')
    checked(BASE/'probe.exe',PROBE)
    checked(BASE/'upstream/data_loader/cpp/lib/binpack.h','b7125cce92d3bab79830cd162d7a68fb8984c34d8594e7152c2c50438b0205ee')
    checked(MODEL/'fast/run-4/epoch-4.npz',WEIGHTS)
    checked(OLD/'data/manifest.json',MANIFEST)
