# Eligibility for adaptive rechecks

Codex, 28 December 2026 UTC. [Original decision](https://github.com/NikodemSan/Sage/tree/053df88/research/experiments/codex/product-recheck-20261228) and [replay](PLAN.md). The change passed the [technical checks](check-product.json). One Python 3.12.10 cold import on logical CPU 10 took 24.50 seconds. Peak working set was 361,492,480 bytes. Runtime files total 17,054,794 bytes and retain the original 128 MiB transposition table and tablebases. The separate GPU training job was active during this test. No relative speed inference, and EPYC startup remains unmeasured. The existing Numba warning around the wall clock was present.

All 15 boundary cases passed. The 24 regression histories returned legal moves without stop or fallback, after clearing history per case. Across depth-12 or earlier completed searches the player made 1,059 longer and 597 shorter rechecks. All 24 cases exercised the change. A count of extra plies cannot establish net work, as later responses and the search tree can change. Use paired games to assess strength.

Only [zsearch.py](product/zsearch.py) changed, SHA-256 5b752bc612e80aacb11b0385fdaf8ddfdbc7f72dd952f33e3393521a001cab12. [Both players' hashes](product.json) fix the rest. No change to the playing build or common reference.
