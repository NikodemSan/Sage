"""Validate the archive with Python and python-chess. Does not start an engine."""
import gzip
import hashlib
import json
import math
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if not __debug__:
    raise RuntimeError("Checks require normal Python without -O.")
plan = json.loads((HERE/'evidence/plan.json').read_bytes())
summary = json.loads((HERE/'evidence/SUMMARY.json').read_bytes())
weights = {
    'control': HERE.parents[1]/'ryzen/epoch4/training/fast/run/epoch-4.npz',
    'wide512': HERE.parent/'training/fast/run-4/epoch-4.npz',
}
def digest(data):
    return hashlib.sha256(data).hexdigest()

def engine_bytes(path, expected):
    # Git can check out the original text files with either newline style.
    data = path.read_bytes()
    if digest(data) == expected:
        return data
    if path.suffix in ('.py', '.json'):
        lf = data.replace(b'\r\n', b'\n')
        for b in (lf, lf.replace(b'\n', b'\r\n')):
            if digest(b) == expected:
                return b
    raise ValueError(f"Expected frozen source or network missing at {path}")

with tempfile.TemporaryDirectory() as tmp:
    dest = Path(tmp)
    for filename in [*plan['harness'], 'plan.sha256', 'recount.py']:
        shutil.copyfile(HERE/filename, dest/filename)
    shutil.copytree(HERE/'assessment',dest/'assessment')
    shutil.copytree(HERE/'evidence',dest/'evidence')
    for model, files in plan['files'].items():
        for file, expected in files.items():
            path = weights[model] if file == 'weights.npz' else HERE.parents[4]/'sage_epyc'/file
            out = dest/'engines'/model/file
            out.parent.mkdir(exist_ok=True,parents=True)
            out.write_bytes(engine_bytes(path,expected))
    games = {}
    scores = []
    for lane in summary['lanes']:
        d = dest/'evidence'/('cpu%d' % lane['cpu'])
        data = gzip.decompress((d/'match.jsonl.gz').read_bytes())
        assert digest(data) == lane['hashes']['match.jsonl']
        (d/'match.jsonl').write_bytes(data)
        assert digest((d/'match.pgn').read_bytes()) == lane['hashes']['match.pgn']
        pairs = {}
        for game in json.loads((d/'verification.json').read_bytes())['games']:
            pairs.setdefault(game['opening'],[]).append(game['score'])
        assert all(len(x)==2 for x in pairs.values())
        scores.extend(sum(x)/2 for x in pairs.values())
        for pgn in (d/'match.pgn').read_text().strip().split('\n\n[Event '):
            pgn = pgn if pgn.startswith('[Event ') else '[Event '+pgn
            i = int(pgn.split('[Round "')[1].split('"')[0])
            assert i not in games
            games[i] = pgn
    assert set(games)==set(range(1,145))
    assert (HERE/'all-games.pgn').read_text() == '\n\n'.join(games[k] for k in sorted(games))+'\n'
    subprocess.run([sys.executable,'-B','recount.py'], cwd=dest,check=True)
    rng = random.Random(12122026)
    samples = sorted(sum(rng.choices(scores,k=72))/72 for _ in range(20000))
    ci = [samples[500], samples[19499]]
    assert ci == summary['paired_95_score']
    assert all(math.isclose(400*math.log10(x/(1-x)),y) for x,y in zip(ci,summary['paired_95_elo']))
    assert summary['cleared_screen'] == (sum(scores)/72 >= .52 and ci[0] > .50)
    print('Verified combined PGN and paired bootstrap',ci)
