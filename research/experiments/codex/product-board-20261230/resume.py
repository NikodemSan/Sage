"""Make a separate timing harness, preserving the original signed inputs."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import R,verify,put,sha,persist
assert __debug__ and sys.argv[1:] in (['run'],['verify'])
lock=verify()
assert lock=='48577443937a91f85e1e191d4e0a20f364f97451dd3621eb686431b6f7304187'
def patch(file,edits):
    data=(R/file).read_bytes()
    for old,new in edits:
        assert data.count(old)==1
        data=data.replace(old,new)
    compile(data,file,'exec')
    name=file.replace('.py','_fixed.py')
    put(R/name,data)
    return name,sha(R/name)
before=b'        getattr(e,n).fill(0)'
after=b"""        if n=='sbuf' and not hasattr(e,n):
            assert 'sbuf' not in e._storage.dtype.names
            continue
        getattr(e,n).fill(0)"""
files=dict([patch('play.py',[(before,after)]),
            patch('timing.py',[(b'from play import',b'from play_fixed import'),
                               (b"R/'timing.py'",b"R/'timing_fixed.py'")]),
            patch('report.py',[(b"call('timing.py'",b"call('timing_fixed.py'")])])
persist(R/'correction.json',dict(lock=lock,harness=files,script=sha(R/'resume.py')))
from report_fixed import report
report(sys.argv[1]=='run')
