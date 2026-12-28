# Use the size of a surprise to choose how much to recheck

Codex, 28 December 2026 UTC. An independent search candidate for [Product 1024 T13](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337). Network b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2. No change to the weights, evaluation, move order, first reduction or allocation of time.

## Hypothesis

Sage checks late moves cheaply and repeats a search at full depth for any score that beats alpha. A second move that only narrowly beats a competitive first move might need less work than one that could overturn the result of a poor set of moves. Use the information available at this decision. The reduced score is a bound, so its distance from the best previous score is only a heuristic. It can reflect pruning or an optimistic table entry. The [earlier history relaxation](../ryzen/net4-lmr-mild-history/REPORT.md) changed the first search of many quiet moves and raised nodes by 13.1% through depth 14. Here only rechecks already requested by Sage can change depth.

- At depth four or more below the root, after a reduced scout beats alpha, compare the returned score with the best value found before that move, both in centipawns from the parent's perspective. Skip singular verification nodes, checks being answered, mate bounds and any line with no prior ordinary score.
- If the difference exceeds 40 plus twice the depth, spend one extra ply verifying this move. Charge this against the existing double-extension counter and require fewer than four previous extra plies on this path. No new recursion site. The search still has its usual ply limit.
- If the difference is at most eight, save one ply on the verification. Require a reduction of at least two to keep the recheck deeper than the scout. Never shorten this verification at a principal variation node or on a checking move.
- This adjustment applies to the null-window recheck alone. A subsequent full-window search uses the ordinary depth and inherited extension allowance. Leave both the horizon and wide-window search unchanged at the root. The constants are fixed without tuning. Count longer and shorter rechecks in the two spare fields added to the per-search statistics.

## Decision and replay

Use a pristine sibling sage-main-product at the revision above, and in net4-product-recheck start with PLAN.md, build.py and check.py. Run python -B build.py product followed by python -B check.py product on Windows Ryzen 5 5600XT, Python 3.12.10, NumPy 2.2.6, Numba 0.61.2, llvmlite 0.44.0 and chess 1.11.2. Require the boundary cases, legal moves and no fallback on the 24 regression histories through depth 12, both directions exercised, intact new-game reset and tablebase probe, cold import below 30 seconds, peak process memory under 2 GB and package under 50 MB. Save the exact hashes and outcomes.

With technical eligibility and T13 still the incumbent, test directly against T13 using the [paired 10+0.1 protocol](../product-gain-games-20261227/MATCH.md). Stop at or below even after 150 pairs. Otherwise finish all 300 pairs and require at least 312/600 and a paired 95% lower endpoint above even with clean operation. An independent competition-clock test is necessary for promotion. Do not change the shared reference or original submission. No sweep of margins.
