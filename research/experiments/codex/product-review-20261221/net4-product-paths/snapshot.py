"""Local recomputable cache for node-matched follow-up. Numeric arrays only."""
from pathlib import Path
import os,hashlib
KEYS='bd st undo hs mvbuf scbuf killers history cont caphist counter ss sbuf corr tt sinfo tinfo acc'.split()
def record(e,path):
    import numpy as np
    assert not e.abort and not e.pondering and e.sinfo.size==32 and e.mode==1
    assert all(isinstance(getattr(e,k),np.ndarray) and getattr(e,k).flags.c_contiguous for k in KEYS)
    h=hashlib.sha256()
    tmp=path.with_suffix('.part'+str(os.getpid()))
    with tmp.open('xb') as dest:
        class Sink:
            def write(self,b):
                h.update(b)
                return dest.write(b)
            def flush(self):dest.flush()
        f=Sink()
        for k in KEYS:np.save(f,getattr(e,k),allow_pickle=False)
        np.save(f,np.asarray(e.game_hashes,dtype=np.int64),allow_pickle=False)
    digest=h.hexdigest()
    if path.exists():
        with path.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==digest
        assert tmp.resolve().parent==path.resolve().parent
        tmp.unlink()
    else:tmp.rename(path)
    return dict(sha=digest,bytes=path.stat().st_size,generation=int(e.sinfo[5]),hashes=len(e.game_hashes),contempt=e.contempt)
def restore(e,path,meta):
    import numpy as np
    assert not e.abort and not e.pondering and e.mode==1 and e.sinfo.size==32
    assert path.stat().st_size==meta['bytes']
    with path.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==meta['sha']
        f.seek(0)
        for k in KEYS:
            x=np.load(f,allow_pickle=False)
            a=getattr(e,k)
            assert a.dtype==x.dtype and a.shape==x.shape,k
            a[:]=x
            del x
        e.game_hashes=np.load(f,allow_pickle=False).tolist()
        assert f.read(1)==b''
    e.contempt=meta['contempt']
    e.last_info={}
    e.tracing=False
    assert meta['generation']==e.sinfo[5] and meta['hashes']==len(e.game_hashes)
    return e
