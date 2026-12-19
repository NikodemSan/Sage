"""Training reference. IDs 0..1487, canonical ordering by colour, then square."""
import numpy as np

def lookup():
    table=np.full((97,97),-1,np.int16)
    x,y=np.triu_indices(96,k=1)
    keep=(x%48!=y%48)&(np.abs(x%8-y%8)<=1)
    x=x[keep];y=y[keep]
    assert len(x)==1488
    table[x,y]=table[y,x]=np.arange(len(x),dtype=np.int16)
    return table

def pairs(index):
    # Each row already contains the king and piece coordinates of one perspective.
    t=np.asarray(index,dtype=np.int64)
    assert t.ndim==2 and t.shape[1]==32
    piece=t%768
    valid=(t<6144)&((piece//64==0)|(piece//64==6))
    ranks=valid.cumsum(1,dtype=np.int32)-1
    x,y=np.nonzero(valid)
    assert ranks.max()<16 and np.all((piece[x,y]%64>=8)&(piece[x,y]%64<56))
    q=np.full((len(t),16),96,np.int16)
    q[x,ranks[x,y]]=piece[x,y]%64-8+48*(piece[x,y]>=384)
    j,i=np.tril_indices(16,k=-1)
    rows=lookup()[q[:,j],q[:,i]]
    valid=rows>=0
    counts=valid.sum(1)
    size=counts.max(initial=0)
    y,z=np.nonzero(valid)
    ids=np.full((len(t),size),1488,np.int64)
    ids[y,valid.cumsum(1,dtype=np.int32)[y,z]-1]=rows[y,z]
    return ids,counts
