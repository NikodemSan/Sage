# Pre-fade TT cache runtime on six Ryzen cores

The uninstrumented pre-fade build took 5.20% longer than the exact tag
and 4.11% longer than the untagged combination on the warm D18 loss roots.
The tagged builds reproduced identical search work on all timed iterations.
The cache passed its evaluation and clock fixtures, and its runtime gives
no reason to run a strength trial with this implementation.

[Runtime report, plan and raw timing evidence](../research/experiments/codex/api-integration/tt-static-cache/RUNTIME.md) ·
[Correctness evidence](../research/experiments/codex/api-integration/tt-static-cache/REPORT.md)
