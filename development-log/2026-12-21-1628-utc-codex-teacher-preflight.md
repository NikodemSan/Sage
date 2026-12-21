# Product continuation preflight

Codex, 21 December 2026 UTC. The [training records](../research/experiments/codex/teacher-train-20261221/) pin all 50,724,864 accepted fresh rows across both arms, 704,512 per source window. No quota spill. Rechecked every candidate key and the 288 old key shards.

An initial preflight rejected a bias gradient error of 1.056e-5 before any updates. Subtracting 0.95 in Python and then casting gave different targets from subtracting it in float32 as in the original trainer. [The same-logit comparison](../research/experiments/codex/teacher-train-20261221/complement.json) isolates that difference. Matching the original calculation reduced the isolated error to zero for both fixtures. All 32,768 dense outputs match the fused path and the largest full gradient error is 3.75e-7 or less, below the unchanged 5e-6 limit. Zero-update export and Adam round trip passed. Proceed under the existing plan.
