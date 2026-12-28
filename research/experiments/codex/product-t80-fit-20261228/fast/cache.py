"""Lossless compact disk cache, optional for replay. Verify every decompressed row against original bytes at construction."""
from pathlib import Path
import hashlib,json,time
from concurrent.futures import ThreadPoolExecutor
import zstandard as z
import numpy as np
H=Path(__file__).resolve().parent
def digest(x):return hashlib.sha256(x).hexdigest()
def read(rec):
    folder='net4-product-t80-data/private/blocks' if rec['file'].startswith('t80-') else 'net4-scale812/fast/blocks'
    data=(H.parents[1]/folder/rec['file']).read_bytes()
    if len(data)!=rec['length'] or digest(data)!=rec['zip']:raise ValueError(rec['file'])
    a=z.ZstdDecompressor().decompress(data,max_output_size=rec['size'])
    if len(a)!=rec['size'] or digest(a)!=rec['plain']:raise ValueError(rec['file'])
    return np.frombuffer(a,dtype='<i2').reshape(-1,36)
