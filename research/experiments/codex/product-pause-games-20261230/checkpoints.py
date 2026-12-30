"""A pause may only preserve whole, replayed opening pairs.

No existing game is discarded, overwritten or restarted. Partial writes and
worker failures cannot create the required pause record.
"""
import hashlib
import json
import os
from pathlib import Path


def read(path):
    return json.loads(path.read_bytes())


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def put(path, **data):
    with path.open('xb') as f:
        f.write((json.dumps(data, indent=2, sort_keys=True)+'\n').encode())
        f.flush()
        os.fsync(f.fileno())


def request_path(out, segment):
    return out/f'pause-{segment}.json'


def request(out, utc):
    state=read(out/'job-status.json')
    assert state['status']=='running'
    put(request_path(out,state['segment']),utc=utc,supervisor=state)


def launch_file(out, segment):
    return out/('launch.json' if not segment else f'resume-{segment}.json')


def verified_file(out, segment):
    return out/('launch-verification.json' if not segment else f'resume-{segment}-verification.json')


def seal_file(out, segment):
    return out/f'checkpoint-{segment}.json'


def records(out, cpu, raw=Path.read_bytes):
    lane=out/f'cpu{cpu}'
    return {name:raw(lane/name) for name in ('match.jsonl','match.pgn')}


def measure(data):
    return {k:dict(bytes=len(b),sha256=digest(b)) for k,b in data.items()}


def progress(out, plan, cpu):
    # Runner replays exactly this prefix against the plan before a seal is accepted.
    data=records(out,cpu)
    n=sum(json.loads(row)['event']=='game' for row in data['match.jsonl'].splitlines())
    assert 0<n<=len(plan['schedule'][str(cpu)]) and n%2==0
    assert data['match.pgn'].endswith(b'\n\n') and data['match.jsonl'].endswith(b'\n')
    return dict(games=n,files=measure(data))


def trace(out, plan, prior, segment, raw=Path.read_bytes, exact=True):
    """Verify append-only history through 'segment' completed pauses."""
    counts={str(i):0 for i in plan['lanes']}
    previous=None
    for j in range(segment):
        seal=seal_file(out,j)
        entry=read(seal)
        launch=read(launch_file(out,j))
        verified=read(verified_file(out,j))
        stop=read(request_path(out,j))
        assert entry['previous']==previous==launch['previous']
        assert verified['plan_sha256']==prior==entry['plan_sha256']
        assert verified['supervisor']==stop['supervisor']==dict(status='running',**launch)
        assert launch['segment']==entry['segment']==j
        assert entry['proof']==measure({p.name:p.read_bytes() for p in (
            launch_file(out,j),verified_file(out,j),request_path(out,j))})
        assert entry['lanes'].keys()==counts.keys()
        active={k for k,n in counts.items() if n<len(plan['schedule'][k])}
        assert set(verified['first_move_by_cpu'])==active
        for k,n in counts.items():
            schedule=plan['schedule'][k]
            if k in active:
                start=verified['first_move_by_cpu'][k]
                assert start['affinity_mask']==1<<int(k) and start['round']==schedule[n]['round']
            row=entry['lanes'][k]
            assert n+(2 if k in active else 0)<=row['games']<=len(schedule) and row['games']%2==0
            counts[k]=row['games']
            data=records(out,int(k),raw)
            if j==segment-1 and exact:
                assert measure(data)==row['files']
            else:
                prefix={s:b[:row['files'][s]['bytes']] for s,b in data.items()}
                assert measure(prefix)==row['files']
            assert sum(json.loads(x)['event']=='game' for x in data['match.jsonl'][:row['files']['match.jsonl']['bytes']].splitlines())==row['games']
        previous=digest(seal.read_bytes())
    return counts, previous


def seal(out,plan,prior,segment,lanes,utc):
    files=(launch_file(out,segment),verified_file(out,segment),request_path(out,segment))
    put(seal_file(out,segment),utc=utc,segment=segment,plan_sha256=prior,
        previous=read(files[0])['previous'],lanes=lanes,
        proof=measure({p.name:p.read_bytes() for p in files}))
    counts,h=trace(out,plan,prior,segment+1)
    assert counts=={str(k):r['games'] for k,r in lanes.items()}
    return h


def complete(out,plan,prior,raw):
    seals=list(out.glob('checkpoint-*.json'))
    segment=len(seals)
    counts,h=trace(out,plan,prior,segment,raw,False)
    launch=read(launch_file(out,segment))
    verified=read(verified_file(out,segment))
    assert launch['previous']==h and launch['segment']==segment
    assert verified['plan_sha256']==prior
    assert verified['supervisor']==dict(status='running',**launch)
    first=verified['first_move_by_cpu']
    assert set(first)=={k for k,n in counts.items() if n<len(plan['schedule'][k])}
    for k,row in first.items():
        assert row['affinity_mask']==1<<int(k)
        assert row['round']==plan['schedule'][k][counts[k]]['round']
