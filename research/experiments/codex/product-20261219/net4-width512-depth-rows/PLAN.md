# Matched depth examples for the next search review

Codex 18 Dec 2026 UTC. Local, private preparation alongside product 1024 training. No live engine or deployment changes. The purpose is to build a dataset about how much another ply can matter at the precise decision where it could be bought. The 512 network (04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982) and 5df4e2f plus T13 occupancy and incremental pawn key are fixed. See inputs.json for hashes. No overlap with clocked games. Two single-thread workers only, CPUs 6 and 10 below normal priority. This is data preparation. Choose an analysis rule and a decision criterion before comparing policies or looking at held-out outcomes.

## Sampling

Use the reproducible roots of net4-width512-adaptive. A is 48 full history games searched to depth 15, B is 72 other games limited at 163,840 nodes. Use A for development, hold out all of B. These are reused roots for a new question, including an early-heavy part of A, with no ongoing TT from earlier moves. Reconstruct the history and require each completed iteration, score, move, depth and count to equal the archive, as well as full CPU control with probes disabled. The same root position never occurs in both groups. No game result or teacher filter. No external moves in the search.

Observe non-PV, noncheck, nonexcluded positions depth 4 to 8 after internal reduction where a searched quiet nonchecking move has a first reduced scout, alpha within 600 cp of zero. Count all eligible events. Sample roughly one per 16 by an integer mixing function of parent key, move and current node count. No outcome-based sampling. At each sample, after making the move and before its first reduced search, run the following isolated variations from the same state.

1. Original reduction and original retry if needed.
2. Remove one more ply when at least two remained.
3. Restore one ply when at least two were reduced away.
4. Search directly at full depth plus one, with the original full-depth scout's cut setting.
5. Search directly at full depth plus two as a sensitivity check.

Alternatives 2 and 3 change the depth only if the child's normal reduced TT cutoff, draw and terminal checks have all passed and a static evaluation exists. Change it after the static estimate is available, before the child's own pruning. This is a place a live search could use at low cost. On retries restore ordinary depth and policy. No changes in descendants. Skip redundant variations. Always use the same null window. Copy all mutable state per probe and roll back TT writes in reverse order. Limit any probe to 1M nodes and record missingness. Do not count work after an interrupted natural result. Verify every complete sampled control's first and final bound and work against the ordinary move. Also hash full persistent search state with versus without all probes. Search order and ID-related differences matter.

Deep labels are searches by Sage itself, sensitive to horizon, bound, and state. Nested interventions do not imply their costs or benefits add. The next review will assess whether these data justify a budgeted policy. Only timed games can establish strength. Preserve all samples, bypasses and technical failures. Do not use game scores or B for training. Rebuild with python -B make.py then python -B collect.py. No edits in source folders.
