"""Verify the Numba signed-key comparison used by the trace."""
from pathlib import Path
import json
import numba
import numpy as np


@numba.njit
def probes(value, key):
    return value[0] == np.uint64(key[0]), value[0] == key[0]


records = []
for k in (-1,-9123456789012345678,1):
    value=np.array([k], dtype=np.int64)
    bad, fixed=probes(value,value)
    assert fixed and bad==(k>=0)
    records.append(dict(key=k,unsigned_cast_match=bad,signed_match=fixed))
print(json.dumps(dict(numba=numba.__version__,numpy=np.__version__,results=records),indent=2))
