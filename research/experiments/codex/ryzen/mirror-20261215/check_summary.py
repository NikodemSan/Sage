"""Unit tests with synthetic data in a temporary directory, never saved as match results."""
from pathlib import Path
import tempfile,json,contextlib,io
from runner import summary,read_json,ROOT
plan=read_json(ROOT/'evidence/plan.json')
for scenario in ('draw','split','win','loss','fault'):
    with tempfile.TemporaryDirectory(dir=ROOT) as d:
        d=Path(d)
        (d/'plan.json').write_text(json.dumps(plan))
        for cpu in plan['lanes']:
            lane=d/f'cpu{cpu}'
            lane.mkdir()
            games=[]
            for row in plan['schedule'][str(cpu)]:
                score=dict(draw=.5,split=float(row['white']=='mirror'),win=1,loss=0,fault=None)[scenario]
                games.append(dict(**row,score=score,termination='init_failure' if scenario=='fault' else 'checkmate'))
            (lane/'verification.json').write_text(json.dumps(dict(cpu=cpu,games=games)))
        b=io.StringIO()
        with contextlib.redirect_stdout(b):summary(d)
        result=json.loads(b.getvalue())
        assert result['games']==96 and result['usable_as_strength_screen']==(scenario!='fault')
        if scenario!='fault':
            expected=dict(draw=.5,split=.5,win=1,loss=0)[scenario]
            assert result['mirror_fraction']==expected
            assert result['paired_95_score']==[expected,expected]
            assert result['cleared_screen']==(scenario=='win')
print('Summary tests passed')
