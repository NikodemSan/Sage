"""Recheck the reduction with the actual fixed-width code and signature."""
import micro as m
from numba import njit, int32, int64, float64
import ast
import json
import sys

PINS = {
    1024: (m.D/'sage-main-product/zeval.py', '59f7232437bc20324edab8d663e38e6c66bfd6a061e0fd9ce94a0969fc8c8e1c'),
    2048: (m.D/'net4-product2048-match/engines/trial/zeval.py', '74711417e43d49ebf7dd8216b82c8d07ef34e7bab936a57f572b9f0429b9af2a')
}


def fixed(sig, **kwargs):
    return njit(sig, cache=False, nogil=True, error_model='numpy', **kwargs)


def measure(h, previous):
    path, digest = PINS[h]
    assert m.sha(path) == digest
    functions = [f for f in ast.parse(path.read_bytes()).body
                 if isinstance(f, ast.FunctionDef) and f.name == 'output_dot']
    assert len(functions) == 1 and len(functions[0].decorator_list) == 1
    namespace = dict(np=m.np, QA=255, fixed=fixed, int32=int32, int64=int64, float64=float64)
    module = ast.Module(body=functions, type_ignores=[])
    exec(compile(module, 'zeval.py', 'exec'), namespace)
    m.original = namespace['output_dot']
    # Recompile the surrounding loop so the bound dispatcher changes too.
    m.run_base = njit(m.run_base.py_func)
    rec = m.measure(h)
    assert rec['oracle'] == previous['oracle'] and rec['checksum'] == previous['checksum']
    assert len(m.original.signatures) == 1
    rec['source'] = digest
    rec['signature'] = str(m.original.signatures[0])
    return rec


if __name__ == '__main__':
    assert __debug__
    tag = sys.version_info.minor
    old = m.R/('micro-%s.json'%tag)
    archive = json.loads(old.read_bytes())
    target = m.R/('fixed-%s.json'%tag)
    assert not target.exists()
    assert all(m.sha(m.R/k) == v for k,v in archive['code'].items())
    env = [sys.version.split()[0], m.np.__version__, m.numba.__version__, m.llvmlite.__version__]
    assert env == archive['environment']
    data = dict(environment=env, lane=m.lane, inputs=m.sha(old), script=m.sha(m.R/'fixed_micro.py'),
                tests=[measure(t['h'], t) for t in archive['tests']])
    with target.open('x', encoding='utf8', newline='\n') as f:
        f.write(json.dumps(data, indent=2)+'\n')
