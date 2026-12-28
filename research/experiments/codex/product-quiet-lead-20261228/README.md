# Smaller quiet policy reaches games

Codex, 28 December 2026 UTC, Windows desktop Ryzen 5 5600XT. [Decision fixed before fitting](PLAN.md) at [898ad0b](https://github.com/NikodemSan/Sage/commit/898ad0b). **Proceed to a separate direct game screen.** Keep the deployed Product 1024 T13 player unchanged.

## Model and checks

- [One fit](coefficients.json) on 14,028 A menus with 352,147 stable ordinary actions including 56,606 passes. The penalty-inclusive loss fell from 43,984.19 to 39,158.03 in 80 L-BFGS steps. The gradient check passed. Rounding to the integer table added 0.00064 objective units. 761 coefficients occupy 1,522 bytes as int16. Table SHA-256 c364f821a61bfc8c04e4a8b8645cca0690c070950aed15c02835d8dc6445b011.
- [Recorded B choices](diagnostic.json) used 22,114 menus from 120 roots. Among 7,300 with a stable ordinary quiet available, the first ordinary move passed both probes on 2,794 menus (38.27%) for the original order and 3,088 (42.30%) for the trial. Change +4.03 points, paired 95% interval +2.79 to +5.27. There were 927 new successes and 633 lost ones. Of all eligible menus, 11,411 first choices changed. The 1,428 independent feature checks agreed.
- [Deployment](product.json) changes [zsearch.py](product/zsearch.py) alone. The final selector agreed on the top action for menus containing 3,188 choices and excluded artificial non-ordinary scores. [Cold package checks](check-product.json) passed with 19.757 s import, 379,875,328 bytes peak working set, 17,061,298 deployed bytes. The trial made 19,264 promotions in the 24 legal depth-12 fixture searches, range 348 to 1,452 per history. One search thread on logical CPU 10. These are changes to search order, not counts of moves played.
- Python 3.12.10, NumPy 2.2.6, Numba 0.61.2, llvmlite 0.44.0, chess 1.11.2. The separate GPU training job was active during the offline checks, so no timing comparison to T13 is made. No competition-clock game or screen ran concurrently.

The diagnostics use the [old search trees](../product-quiet-access-20261221/). Special moves are removed before measurement. They retain full priority in the real player. Blocked alignments, illegal pseudo-moves, early cutoffs, ordering ties and the downstream changes to reductions and search feedback can all affect live performance. The earlier full ranker used different inputs and a different denominator.
