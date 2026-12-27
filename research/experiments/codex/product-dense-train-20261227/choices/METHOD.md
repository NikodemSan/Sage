# Measuring the fourth export

Codex, 27 December 2026 UTC. The [spending rule](../PLAN.md) predates training. This code was checked with the release only while the candidate trained. It evaluates the fourth export once. All six panels were used before and some share positions. A saving on them is a reason to spend game time, never a promotion or Elo claim.

## Evidence and signs

[checked.json](checked.json) fixes the ordering and hashes of 218,271 child or protected scores and the training key. The packed kernel with all extra projections zero reproduced the published Product 1024 scores on every row. Independently summing the original weights in signed integers reproduced 17,435 of those scores on a targeted subset before grading. The primary panel comprises 4,794 quiet choices in games. It is a subset of 6,763 disagreements with 3,159 and 3,604 roots by colour. The 360 deeper quiet regrades are a further subset. The 1,536 archive regrades at two budgets use exactly the same decisions.

For each pair the engine chooses the child with the lower score for the opponent. A tie costs half the absolute teacher gap. The gap is capped at 300 cp. [choices.py](choices.py) checks the child formulation against the root player's loss, with both move orders. [audit.py](audit.py) independently checks row membership, teacher scores, signs, ties, panel costs, and the 95% paired intervals using 20,000 resamples of entire source frames or paired openings. It also recomputes 21,531 model scores per network from the unmodified arrays, including all protected rows, game disagreements and deeper regrades, plus 4,096 sampled archived positions. The decision archive stores rows in this order.

1. The full base and trial arrays start with 837 protected rows, followed by both children of 1,536 regrades, 100,418 archive pairs and 6,763 played disagreements.
2. Each panel's evidence columns are the two base scores, two trial scores, teacher gap (second minus first in child perspective), group and piece count. The game IDs refer to the previous decisions record.
3. Savings are base cost less candidate cost. The primary direction and two supporting checks are fixed by the plan. Piece-count breakdowns and the other panels are descriptive.

## Replay

Restore sibling folders as in the [training record](../LAUNCH.md), [cost comparison](../../product-dense-20261226/REPLAY.md), [pressure study](../../product-pressure-20261226/README.md) and the paths in checked.json. The previous evaluation tool is net4-product-review14/quality.py. Use an empty sibling named net4-product-dense-choices for the three Python sources. Run in order with bytecode writes disabled. The package check stages separate fresh import caches and all 70 table files.

```
python3.14 -B choices.py check
python3.12 -B package_check.py
python3.14 -B package_check.py
python3.14 -B choices.py final
python3.14 -B audit.py
```

Use the exact runtime versions in the cost study. The two [package checks](package_check.py) follow training, each with a fresh process. They require matching search trees and scores on ten complete depth-14 histories, the intended runtime settings, a working tablebase and matching model hashes. The memory and size checks cover the entire player. The 30 s gate is for the 3.12 cold import. Any single startup time on the Ryzen is a local observation with uncertain transfer to the event CPU.
