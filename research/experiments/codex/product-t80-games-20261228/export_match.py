"""Build a lossless, replayable public copy. Run after verification, without private stderr."""
from pathlib import Path
import gzip
import json
import sys

R = Path(__file__).resolve().parent
OUT = R / "public"
def read(p):
    return json.loads(p.read_bytes())

def put(name, data):
    target = OUT / name
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.is_file():
        with target.open('xb') as f:
            f.write(data)
    assert target.read_bytes() == data

def transfer(path, compact=False):
    name = path.relative_to(R)
    raw = path.read_bytes()
    if compact:
        data = gzip.compress(raw, compresslevel=6, mtime=0)
        assert gzip.decompress(data) == raw
        put(str(name)+'.gz', data)
    else:
        put(name, raw)

def main(phase):
    assert phase in ('first','both')
    for name in ["prepare.py","runner.py","referee.py","launch_check.py","combine.py","recount.py","openings.py","opening-audit.json","order.json","session.py","MATCH.md","frozen.json","first/pins.json","first/spec.json","first/evidence/plan.json","second/pins.json","second/spec.json","second/evidence/plan.json"]:
        transfer(R/name)
    for n in ('export_match.py','readout.py'):
        transfer(R/n)
    for index, half in enumerate(['first','second'][:1+(phase=='both')]):
        out=R/half/'evidence'
        name=('first','both')[index]
        data=read(R/(name+'-result.json'))
        assert data['games']==300*(index+1)
        assert read(out/'job-status.json')=={'status':'verified','summary':'SUMMARY.json'}
        for f in ('launch.json','launch-verification.json','job-status.json','SUMMARY.json','preflight-host.json'):
            transfer(out/f)
        for cpu in (0,2,4,6,8,10):
            lane=out/f'cpu{cpu}'
            assert read(lane/'verification.json')['cpu']==cpu
            transfer(out/f'preflight-cpu{cpu}.json')
            transfer(lane/'verification.json')
            transfer(lane/'match.jsonl',True)
            transfer(lane/'match.pgn')
        # Preserve the blank line required to separate PGN records, including the last.
        put(half+'/evidence/.gitattributes', b'*.pgn -text whitespace=-blank-at-eof\n')
        for suffix in ('-scores.json','-result.json','-readout.json'):
            transfer(R/(name+suffix))
    print('Lossless copy ready. Run combine.py', phase, 'within public to verify.')

if __name__ == '__main__':
    main(*sys.argv[1:])
