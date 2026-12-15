"""Exploratory 203M x4 minus 812M x4 error. Run python -B phase_summary.py here."""
from pathlib import Path
import json, hashlib
import numpy as np
def read(name):return json.loads(Path(name).read_bytes())
rows=read("test.json")
assert hashlib.sha256(Path("test.json").read_bytes()).hexdigest()==read("audit.json")["test"]
v=read("fast/run-4/verified.json")
target=np.array([r["cp"] for r in rows])
err={k:abs(np.array(x["per_row"])-target) for k,x in v["scores"].items()}
for k,x in err.items():assert x.mean()==v["scores"][k]["mae"]
n=np.array([sum(c.isalpha() for c in r["fen"].split()[0]) for r in rows])
groups=[(r["source"],r["cpu"],r["game"]) for r in rows]
u=sorted(set(groups))
index=np.array([u.index(g) for g in groups])
assert len(u)==v["groups"]
sample=np.random.default_rng(151226).integers(len(u),size=(10000,len(u)))
gain=err["reference"]-err["four"]
for lo,hi in [(7,32),(7,8),(9,20),(21,32),(9,32)]:
    use=(n>=lo)&(n<=hi)
    denom=np.bincount(index[use],minlength=len(u))[sample].sum(1)
    numer=np.bincount(index[use],weights=gain[use],minlength=len(u))[sample].sum(1)
    ci=np.quantile(numer[denom>0]/denom[denom>0],[.025,.975])
    print(lo,hi,int(use.sum()),"MAE", {k:round(float(a[use].mean()),3) for k,a in err.items()},"gain",round(float(gain[use].mean()),3),"95%",ci,"sum",gain[use].sum())
