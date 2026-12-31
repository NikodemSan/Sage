"""Obtain fresh uninstrumented depth-12 results for the pinned player."""
from build import activate, ROOT, BUILD, HERE, NET
import json, sys
activate(0)
sys.path.remove(str(BUILD))
import agent, check_sage65, zsearch
from pathlib import Path
assert agent.WEIGHTS == NET and check_sage65.settings_match() and Path(zsearch.__file__).parent == ROOT
rows = list(check_sage65.traces(agent))
assert len(rows) == 24
path = HERE/'stock.json'
raw = json.dumps(dict(fixtures=rows),separators=(',',':'))+'\n'
if path.exists():
    assert json.loads(path.read_bytes()) == json.loads(raw)
else:
    path.write_text(raw, encoding='utf8',newline='\n')
print('Stock',len(rows),sum(r['nodes'] for r in rows),flush=True)
