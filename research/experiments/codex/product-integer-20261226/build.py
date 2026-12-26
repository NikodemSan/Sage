"""Materialize two private players from the verified Product 1024 package."""
from pathlib import Path
import hashlib
import json

R = Path(__file__).resolve().parent
D = R.parent
MAIN = D/'sage-main-product'
LIVE = D/'net4-product-quiet-live'
SOURCE = 'f2d6dcae460be3047e4a1b96d6ddf2e575b484b0'
PROVENANCE = '7f42f493f574c84a15066cab4307e7aff2867e7a08e540f83d08bf471331dc63'
HEAD = 'd88f4d1a3c168557ccac988f710d129320fc6f3f1cfdce659364889db9e516b5'
HISTORIES = 'bad688903d9b16e97f6a2601c6accb13d03cf2454b3fa2c80f04783bcdee31dc'
OLD = '0c8a5230f53fb8e3860e3a2a88b330c60bd0c31e1003b9b95af8b46c4b81a907'
CPUS = (0,2,4,6,8,10)
ARMS = ('base', 'trial')


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def put(p, buf):
    if p.exists():
        assert p.is_file() and not p.is_symlink() and p.read_bytes()==buf, p
    else:
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open('xb') as f:
            f.write(buf)


def persist(p, obj):
    put(p, (json.dumps(obj, sort_keys=True, separators=(',',':'),allow_nan=False)+'\n').encode())


def change(s,a,b,n=1):
    assert s.count(a)==n,(a,s.count(a))
    return s.replace(a,b)


def transform(n, buf):
    if n not in ('zsearch.py','zeval.py','zengine.py'):
        return buf
    s = buf.decode('utf8')
    if n in ('zsearch.py','zeval.py'):
        s=change(s,'int16[:, ::1], float64[::1], int32','int16[:, ::1], int16[::1], int32',
                 2 if n=='zsearch.py' else 1)
    if n=='zengine.py':
        s=change(s,'z["w1"].astype(np.int16)','z["w1"]')
        s=change(s,'z["w2"].astype(np.int16).astype(np.float64)','z["w2"]')
        s=change(s,'        self.mode = 1 if self.blend',
                 '        self.w2 = ze.pack(self.w1, self.w2)\n        self.mode = 1 if self.blend')
    if n=='zeval.py':
        s=change(s,'import os\n','import os\nfrom zpaired import paired, pack\n')
        s=change(s,'dst=acc[ply,side]; bias=',
                   'dst=acc[ply,side].view(np.int16); bias=')
        s=change(s,'dst=acc[node,side]; src=acc[node-1,side]',
                   'dst=acc[node,side].view(np.int16); src=acc[node-1,side].view(np.int16)')
        # Keep the original zero-weight dummy mode, which has a conventional 256 head.
        start=s.index('@fixed((int32[::1], int32[::1], float64[::1]')
        end=s.index('@fixed(',start+1)
        s=s[:start]+s[end:]
        start=s.index('    out=512 if h==1024 else h')
        end=s.index('    result=base+',start)
        s=s[:start]+'''    # Neural channels occupy the first h int16 cells of each int32 row.
    # The original metadata at int32 indices h through h+15 is untouched.
    total=np.int64(0)
    if h==1024:
        bucket=min(7,max(0,(count-2)//4))
        offset=bucket*(h+4)
        total=paired(acc[ply,side].view(np.int16),acc[ply,side^1].view(np.int16),
                     w2[offset:offset+h+4],h)
'''+s[end:]
        s=change(s,'np.zeros(8*513,np.float64)','np.zeros(8*513,np.int16)')
    compile(s,n,'exec')
    return s.encode()


def build():
    assert __debug__ and sha(MAIN/'provenance.json')==PROVENANCE
    assert sha(R/'zpaired.py')==HEAD
    assert sha(LIVE/'cases.json')==HISTORIES and sha(LIVE/'timing1.json')==OLD
    for tag in (12,14):
        check=read(R/f'fixed-{tag}.json')
        old=read(R/f'micro-{tag}.json')
        assert check['script']==sha(R/'fixed_micro.py')
        assert check['inputs']==sha(R/f'micro-{tag}.json') and old['code']['zpaired.py']==HEAD
        assert check['tests'][0]['h']==1024 and check['tests'][0]['ratio']<=.75
        assert check['tests'][0]['oracle']==old['tests'][0]['oracle']
    keys=read(MAIN/'provenance.json')['file_sha256']
    pins={n:v for n,v in keys.items() if not n.startswith('syzygy/')}
    assert len(pins)==7
    info={}
    for arm in ARMS:
        files={}
        for n,expected in pins.items():
            source=MAIN/n
            assert sha(source)==expected
            data=source.read_bytes()
            path=R/arm/n
            put(path,data if arm=='base' else transform(n,data))
            files[n]=sha(path)
        if arm=='trial':
            put(R/arm/'zpaired.py',(R/'zpaired.py').read_bytes())
            files['zpaired.py']=HEAD
        info[arm]=files
    persist(R/'inputs.json',dict(engines=info,source=SOURCE,provenance=PROVENANCE,histories=HISTORIES,
            previous=OLD,builder=sha(R/'build.py'),fixed={t:sha(R/f'fixed-{t}.json') for t in (12,14)}))
    print('Verified inputs',verify(),flush=True)


def verify(arms=ARMS):
    assert __debug__
    lock=read(R/'inputs.json')
    assert lock['builder']==sha(R/'build.py') and lock['source']==SOURCE
    for a in arms:
        assert a in ARMS
        for n,h in lock['engines'][a].items():
            assert sha(R/a/n)==h,(a,n)
    return sha(R/'inputs.json')


if __name__=='__main__':
    build()
