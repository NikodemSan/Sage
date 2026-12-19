"""Reproduce the local, portable, test candidate from independently pinned archives. No engine import."""
from pathlib import Path,PurePosixPath
import ast,json,hashlib,sys,zipfile,os
R=Path(__file__).resolve().parent
D=R.parent
F=D/'net4-product1024-match'
M=D/'net4-product1024-confirmation'
O=R/'Sage-Product1024-T13-local.zip'
def read(p):return json.loads(p.read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
def fsha(p):return sha(p.read_bytes())
def contents():
    a=F/'postmatch-sha256.json'
    v=M/'evidence/plan.json'
    assert fsha(a)=='0e28b32e9b0eca7004a963019e887a6a04ce83dd208d61538e31b81cc02754ac'
    assert fsha(v)=='37d945f51baeadf04d062b00e4ad4867f071394e910d6d94ee25476e5690432d'
    raw=read(v)['files']['trial']
    t21=read(a)
    pins=read(F/'pins.json')['trial']
    assert fsha(F/'pins.json')==t21['pins.json']
    assert all(pins[k]==raw[k] for k in pins) and len(pins)==7
    assert pins['weights.npz']=='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
    allowed=set(pins)|{name for name in raw if name.startswith('syzygy/') and name.endswith(('.rtbw','.rtbz'))}
    assert len(allowed)==77 and set(raw)-allowed=={'provenance.json'}
    # Legacy provenance describes a different network and is not loaded.
    rows={}
    for name in sorted(allowed):
        path='engines/trial/'+name
        assert '..' not in PurePosixPath(name).parts and not PurePosixPath(name).is_absolute()
        b=(F/path).read_bytes()
        assert sha(b)==t21[path]==fsha(M/path)==raw[name]
        if name.endswith('.py'):
            assert b'provenance.json' not in b
            ast.parse(b,filename=name)
        rows[name]=b
    prov=dict(variant='Sage Product 1024 with T13, private candidate',author='Codex',date_utc='2026-12-19',
              status='Local working challenger only. No promotion or new rating claim.',
              origin='5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38',fast_archive_sha256=fsha(a),competition_plan_sha256=fsha(v),
              weights_sha256=pins['weights.npz'],training='Product 1024 after 4 passes on 811597824 positions, seed 151226, paired clipped channels.',
              runtime='agent.get_move(fen, time_left_ms), 1 thread, 128 MiB TT. Unmodified executable files from T21 and T23.',
              replaced_nonruntime_metadata_sha256=raw['provenance.json'],
              file_sha256={n:sha(b) for n,b in rows.items()})
    rows['provenance.json']=json.dumps(prov,sort_keys=True,indent=1).encode('utf-8')+b'\n'
    return rows
def test(rows):
    with zipfile.ZipFile(O) as z:
        assert len(z.infolist())==len(set(z.namelist()))==len(rows)==78 and set(z.namelist())==set(rows)
        assert all(z.read(n)==b for n,b in rows.items())
        assert z.testzip() is None
        raw=sum(d.file_size for d in z.infolist())
        assert max(raw,O.stat().st_size)<50000000
    return dict(file=O.name,bytes=O.stat().st_size,uncompressed=raw,sha256=fsha(O),files=len(rows),
                matching_engine_and_tablebase_files=77,code=fsha(Path(__file__)),manifest={k:sha(v) for k,v in rows.items()})
def main():
    rows=contents()
    if sys.argv[1:]==['verify']:
        out=test(rows)
        assert read(R/'verified.json')==out
    else:
        assert len(sys.argv)==1 and not O.exists() and not (R/'verified.json').exists()
        with zipfile.ZipFile(O,'x',compression=zipfile.ZIP_STORED) as z:
            for n,b in sorted(rows.items()):
                info=zipfile.ZipInfo(n,date_time=(2026,12,19,0,0,0))
                info.create_system=3
                info.external_attr=0o100644<<16
                z.writestr(info,b)
        out=test(rows)
        with (R/'verified.json').open('x',encoding='utf-8') as fp:json.dump(out,fp,sort_keys=True,indent=1)
    print({k:v for k,v in out.items() if k!='manifest'})
if __name__=='__main__':main()

