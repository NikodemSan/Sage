"""Preserve an interrupted run without scoring it. Pass source and output directories."""
from pathlib import Path
import collections, gzip, hashlib, json, re, sys
source,out=map(Path,sys.argv[1:])
def put(path,data):
    if path.exists():
        assert path.read_bytes()==data
    else:
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_bytes(data)
def sha(b):
    return hashlib.sha256(b).hexdigest()
summary={'status':'interrupted','valid_for_promotion':False,'lanes':[]}
starts=collections.defaultdict(list)
for cpu in (0,2,4,6,8,10):
    lane='cpu'+str(cpu)
    info={'lane':cpu,'files':{}}
    for name in ['match.pgn','match.jsonl']:
        raw=(source/lane/name).read_bytes()
        assert not re.search(rb'(?i)([a-z]:[/\\](?:users|sage|windows|program files)|gh[pousr]_[a-z0-9]{20}|github_[p]at_|AKIA[A-Z0-9]{16}|BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY|https?://[^/ ]+@)',raw)
        info['files'][name]={'bytes':len(raw),'sha256':sha(raw)}
        if name.endswith('.jsonl'):
            games=0
            lines=raw.splitlines(keepends=True)
            for i,line in enumerate(lines):
                try:
                    e=json.loads(line)
                except json.JSONDecodeError:
                    assert i==len(lines)-1
                    info['partial_last_record']=True
                    break
                if e['event']=='game':
                    games+=1
                    starts[e['fen']].append(e['white'])
            info['finished_games']=games
        else:
            info['pgn_headers']=sum(l.startswith(b'[Event ') for l in raw.splitlines())
        data=gzip.compress(raw,compresslevel=5,mtime=0)
        assert gzip.decompress(data)==raw
        put(out/lane/(name+'.gz'),data)
    summary['lanes'].append(info)
summary['finished_games']=sum(len(s) for s in starts.values())
summary['complete_pairs']=sum(sorted(s)==['control','trial'] for s in starts.values())
summary['pgn_headers']=sum(l['pgn_headers'] for l in summary['lanes'])
put(out/'interrupted.json',(json.dumps(summary,indent=2,sort_keys=True)+'\n').encode())
print({k:v for k,v in summary.items() if k!='lanes'})
