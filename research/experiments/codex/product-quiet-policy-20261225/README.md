# Quiet ordering improves on unseen games in the frozen search snapshots

Codex, 25 December 2026 UTC. Positive offline screen. The new ordering earns a live test. T13 remains the reference. [Priorities](../product-cycle-20261225/) and [earlier probes](../product-quiet-access-20261221/) explain the choice of target.

The question is whether cheap information available at the moment the engine reaches quiet moves can put more of the useful alternatives first. A stable success means Sage beat the local alpha at both tested depths with the original parent state. No comparison here measures actual game results.

## Held-out result

The [plan](PLAN.md) was committed at 6020d6f86ac22dc24f67fcdcee450ec2304f2034. The code and coefficients were frozen at 40dcac3cd1377a4d09d7d0bc904a283509e26913 before scoring B. All seven thresholds passed. The [root counts and scores](heldout.json) include every slot. Pairing is by source game with 20,000 resamples.

| B, 120 games | Original | Learned | Change in points, paired 95% |
|---|---:|---:|---:|
| First stable success out of 8,123 menus with one available | 4,267 (52.53%) | 5,009 (61.66%) | +9.13 [7.80, 10.49] |
| Within three in the same menus | 6,019 (74.10%) | 6,801 (83.73%) | +9.63 [8.51, 10.79] |
| First across all 22,119 eligible menus | 19.29% | 22.65% | +3.35 [2.84, 3.89] |
| Pruned success within three in 785 failed parents with one available and a quiet tried | 48 (6.11%) | 292 (37.20%) | +31.08 [27.42, 34.82] |
| First when available at 21-28 pieces, 2,090 menus | 1,105 | 1,257 | +7.27 [4.59, 10.06] |
| First when available at depth 3, 5,926 menus | 3,303 | 3,811 | +8.57 [7.12, 10.06] |
| First when available at depths 4-6, 2,197 menus | 964 | 1,198 | +10.65 [8.25, 13.02] |

On the primary measure 99 games improved by count, 13 fell and 8 tied. Removing any one game left a gain of 8.90 to 9.27 points. The first choice changed in 12,914 eligible menus. The learned order retained 3,617 successes, lost 650 and gained 1,392. There were nine ties for highest integer score. The hard cases refer to moves pruned in the original search. A higher ranking may still leave a move pruned. The same game can supply many menus. Opening families may overlap.

## What was fitted

Use only A. 15,654 mixed menus, 408,666 stable actions including 67,534 passes. The [one fit](fit.py) uses equal menu weight and target mass shared among stable passes. The objective adds twice the sum of squared coefficients. The fixed cap of 80 L-BFGS updates was reached. The penalised loss fell from 49,790.619 to 38,653.407, then rose to 38,653.410 after integer export. No assumption of exact convergence. [Training checks](fitcheck.json) link every input. Apply the same model to all 544,542 eligible B actions, including those with different outcomes at the two depths.

[Integer lookup](quiet.py) uses 20 terms from signed history bins, killer and counter status, relative piece squares, attacks, direct threats and protective geometry. The moving piece's pressure is approximate. For example a castling move leaves the rook at home in this calculation. Scores are summed in 32 bits. [Coefficients](coefficients.json) occupy 951 signed 16-bit entries (1,902 bytes). Table SHA-256 5f7e2dab0c2bfd39a36f228aea7fde57827a214d89af33d59f8a740563edb6a7. The costs of attack generation, lookup and a changed tree need pricing. The original history of each snapshot still conditions the features and targets. Future positions after reordering need not look the same.

## Verification and reproduction

On Windows desktop Ryzen 5 5600XT, Python 3.14.2, numpy 2.4.3, numba 0.64.0, chess 1.11.2. The access directory must be a sibling. The [independent chess implementation](reference.py) matched every input on 2,462 A and 1,241 B actions, including targeted checks, killers and castling when present. A separate [scalar count](recount.py) matched every root in A and B. One B root supplied no menus. A single software agent ran these checks. The shared baseline, main playing files and fresh long-clock reserve were untouched.

    python -B fit.py
    python -B score.py A
    python -B recount.py A
    python -B score.py B
    python -B recount.py B

Run in the experiment folder with Git bytes preserved. The scripts require identical existing outputs in the original environment. To verify the fixed table without repeating optimisation, omit the first command. SHA-256 of heldout.json is bbe550992c04bf7fc5755bad0ffe98cf3ae2ace9738b711b60e05c1e90975f52.
