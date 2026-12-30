"""Synthetic mate-in-one replies exercise the referee and append path without the players."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parent/'match'))
import runner as r
import checkpoints as cp
import referee


class Mate:
    def __init__(self, label, inc):
        self.process=SimpleNamespace(stdin=io.StringIO())
        self.label=label

    def receive(self, budget):
        if not self.process.stdin.tell():
            return referee.ready_for(self.label)
        return dict(move='f7g7',fallback=False)

    def close(self):
        self.process.stdin.close()


def reject(f):
    try:
        f()
    except AssertionError:
        return
    raise AssertionError('invalid data was accepted')


def test(out):
    schedule=[dict(round=i+1,fen='7k/5Q2/6K1/8/8/8/8/8 w - - 0 30',
                   white=r.ARMS[i%2],black=r.ARMS[1-i%2],arm='trial',opening=f'mate-{i//2}') for i in range(6)]
    plan=dict(schedule={'0':schedule},lanes=[0],timing=r.TC,dependencies=r.versions(),import_limit_ms=30000)
    cp.put(out/'plan.json',**plan)
    h=r.sha(out/'plan.json')
    r.validate=lambda *args:(plan,{a:a for a in r.ARMS})
    r.pin=lambda cpu:None
    referee.Agent=Mate
    previous=None
    for segment in range(3):
        job=dict(pid=1,segment=segment,previous=previous)
        cp.put(cp.launch_file(out,segment),**job)
        state=dict(status='running',**job)
        (out/'job-status.json').write_text(json.dumps(state),encoding='utf8')
        cp.put(cp.verified_file(out,segment),plan_sha256=h,supervisor=state,
               first_move_by_cpu={'0':dict(affinity_mask=1,round=1+2*segment)})
        if segment<2:
            cp.request(out,'fixture')
        with redirect_stdout(io.StringIO()):
            r.run(None,out,0,segment)
        with redirect_stdout(io.StringIO()) as buf:
            r.verify(None,out,0,partial=True)
        p=json.loads(buf.getvalue())
        assert p['games']==2*segment+2
        if segment==2:
            break
        previous=cp.seal(out,plan,h,segment,{0:p},'fixture')
        pg=out/'cpu0'/'match.pgn'
        data=pg.read_bytes()
        pg.write_bytes(b'!'+data[1:])
        reject(lambda:cp.trace(out,plan,h,segment+1))
        pg.write_bytes(data)
        rows=out/'cpu0'/'match.jsonl'
        raw=rows.read_bytes()
        rows.write_bytes(raw[:raw.rfind(b'\n',0,-1)+1])
        reject(lambda:cp.progress(out,plan,0))
        rows.write_bytes(raw)
        assert cp.trace(out,plan,h,segment+1)==({'0':p['games']},previous)
    cp.complete(out,plan,h,Path.read_bytes)
    with redirect_stdout(io.StringIO()) as buf:
        r.verify(None,out,0)
    assert [x['round'] for x in json.loads(buf.getvalue())['games']]==list(range(1,7))
    print('Six synthetic mates replayed in order across two verified pauses. Altered PGN and partial pair rejected.')


if __name__=='__main__':
    assert __debug__
    with TemporaryDirectory() as d:
        test(Path(d))
