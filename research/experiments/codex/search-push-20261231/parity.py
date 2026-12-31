"""Compare the clean patch to the frozen match binary on the stock search histories."""
import json
from pathlib import Path
import sys
import time
from tempfile import TemporaryDirectory

from build import activate, ROOT, HERE, BUILD, sha
from confirm import load_module
from export import sources
from changes import generate


def main():
    original, updated = sources()
    manifest = json.loads((HERE/'confirm/manifest.json').read_bytes())
    generate(manifest['mask'])
    assert all(sha(BUILD/name)==manifest['hashes'][name] for name in updated)
    with TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for name, data in updated.items():
            (tmp/name).write_text(data,encoding='utf8',newline='\n')
        (tmp/'params.json').write_bytes((ROOT/'params.json').read_bytes())
        activate(0)
        sys.path.remove(str(BUILD))
        sys.path.insert(0,str(tmp))
        start = time.monotonic()
        import agent
        cold = time.monotonic()-start
        import zengine, zsearch, check_sage65 as check
        assert Path(zengine.__file__).parent == Path(zsearch.__file__).parent == tmp
        assert check.settings_match() and agent.WEIGHTS == manifest['net']
        traces = list(check.traces(agent))
        candidate = load_module('zsearch')
        sys.modules["zsearch"] = candidate
        try:
            driver = load_module('zengine')
        finally:
            sys.modules["zsearch"] = zsearch
        assert driver.zs is candidate
        agent.ENGINE = driver.Engine(str(agent.PATH))
        assert traces == list(check.traces(agent)) and len(traces) == 24
        out = dict(cold_s=cold, hashes={name:sha(tmp/name) for name in updated},
                   nodes=sum(r['nodes'] for r in traces), histories=traces)
        (HERE/'parity.json').write_text(json.dumps(out,separators=(',',':'))+'\n',newline='\n')
        print("Cold s",cold,"Matched",len(traces),"nodes",out['nodes'])

if __name__ == '__main__':
    main()
