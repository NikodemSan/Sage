"""No play, imports, training, or benchmark. Confirm that both clock variants generate correctly."""
from configure import *
import ast
hash512='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
for inc,panel,tc,pairs in [(100,'net4-width512-match','10+0.1',300),(500,'net4-width512-120p05','120+0.5',72)]:
    spec=dict(question='Dry assemble only',event='Dry assembly only',clock=tc,
              panel=panel,pairs=pairs,changed=['zboard.py','zsearch.py'],
              arms={arm:dict(path='net4-width512-fast/'+tag,network=hash512,shape=[6145,512],occupancy=(tag=='fast'))
                    for arm,tag in [('control','k8'),('trial','fast')]})
    import tempfile
    dest=Path(tempfile.mkdtemp(prefix=f'sage-assembly-check-{inc}-',dir=U.parent)).name
    create(dest,spec,"Do not run. Script generation and syntax checks only. No planned match, no new data. "*4)
    r=directory(dest)
    for name in ('runner.py','referee.py','launch_check.py','recount.py'):
        s=(r/name).read_text(encoding='utf-8-sig')
        ast.parse(s)
        assert 'fast512' not in s and 'wide512' not in s
    a=(r/'runner.py').read_text()
    f=(r/'referee.py').read_text()
    assert f"'increment_ms': {inc}" in a and f'assert increment == {inc}' in f
    assert f"TimeControl='{tc}'" in f
    assert ('def match_budget' in f)==(inc==100)
    assert ('zengine.budget = match_budget' in f)==(inc==100)
    assert f'Fixed {2*pairs} games' in a
    assert not (r/'evidence').exists()
    print(tc,'syntax and clock selection passed')

