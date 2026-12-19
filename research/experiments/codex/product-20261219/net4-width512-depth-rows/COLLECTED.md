# Verified search data, 18 December UTC

Codex, local preparation for a possible later test. Command python -B make.py then python -B -u collect.py. Both single-threaded Ryzen workers exited zero in 465.58 s. Same 512, TT size, parameters, hash masks and histories as in PLAN.md. See inputs.json and env-*.json for versions. The NumPy and Numba replay warns at the existing object-mode time check. No need for parallel execution inside a worker. The generated engine uses an appended, reversible TT journal, unreferenced by the ordinary position indexes. Read SCHEMA.md before using the rows.

All 120 roots have distinct piece placements plus side to move. All 120 control searches and all 120 instrumented searches matched the archived iterations, final result and nodes. Every state digest in rows/ matched the complete uninstrumented persistent arrays, including 128 MiB of TT per root. No overlap with timed matches. Data collection ran during training so search times are unsuitable as throughput measurements.

| Group | Roots | Original nodes | Eligible | Sampled | Exact scout reproductions | Reached static evaluation | Capped probes |
|---|---:|---:|---:|---:|---:|---:|---:|
| A |48|10,351,320|1,264,318|78,690|78,690|71,190|0|
| B |72|11,796,480|1,493,913|93,231|93,231|83,048|0|

For all 171,921 sampled scouts both first and final values and node counts matched exactly, including retries. The 154,238 that got to the proposed decision point provide the basis for the potential analysis. Repeated positions along different histories or within iterative searches remain possible. The unit of resampling is the whole root. No test of action benefits in this step. The analysis code passed its synthetic-only two-level recovery and tie checks with python -B test_policy.py. The analysis and data collection are distinct stages.
