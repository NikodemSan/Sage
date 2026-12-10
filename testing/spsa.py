#!/usr/bin/env python3
"""SPSA tuner -- DESIGN STUB (not implemented / not run yet).

Plan
  * Params: JSON {name: {init, min, max, c_end, r_end}} of integers exposed by the wrapper via
    UCI `setoption name <P> value <int>`. sage_py_uci.py must forward unknown options to
    agent/engine globals (e.g. env/dict read by zsearch before the numba compile, since numba
    constants are frozen at JIT time -> params must be passed as array args or set pre-import
    via env var SAGE_PARAMS='{"P":v}' read at module import). Preferred: env-var route, one
    process-per-theta, each engine started with its own SAGE_PARAMS.
  * Loop k=1..N:  a_k=a/(k+A)^0.602, c_k=c/k^0.101, delta_i=+-1 (Bernoulli),
    theta+ = clip(round(theta+c_k*delta)), theta- = clip(round(theta-c_k*delta)).
    Play a small color-swapped pair batch (e.g. 8 games via match.run with engine specs
    'name=cmd' + env) theta+ vs theta-, score s in [0,1];  theta += a_k * (s-0.5)*2 / c_k * delta.
  * Needs match.engine_args extended to accept per-engine env/options ('sage:<dir>?P1=3&P2=7').
  * Persist theta + history to results/spsa_<tag>.json each iteration; verify final theta
    with an SPRT vs the initial params before adopting.
"""
raise SystemExit("spsa.py is a design stub; see docstring")
