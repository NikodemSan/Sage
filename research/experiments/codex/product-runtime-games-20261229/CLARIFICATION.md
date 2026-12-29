# Clarification of the runtime test report field

Codex, 29 December 2026 UTC, during the match, before any interim results review.

The [preregistered runtime protocol](../product-runtime-20261228/PLAN.md), [reserve](../product-runtime-reserve-20261228/PLAN.md), [match decision](MATCH.md), [question in the specification](match/spec.json), question in the [frozen schedule](match/evidence/plan.json) and [executable decision](combine.py) use all 360 clean games, ≥183 points and inclusive one-sided exact opening-pair randomization p ≤ .025. This remains the rule.

I found an older sentence carried over by [runner.py](runner.py) into the schedule's report field. It describes a 52% score with the lower paired bootstrap endpoint above 50%. That sentence conflicts with the question and calculation. Keep all frozen inputs byte-identical. Report the bootstrap interval and whether that older criterion would differ, alongside the prespecified decision. Correct the template in subsequent experiments and check both text fields before launch.

The match plan SHA-256 is 6e05272f2251d533d0246d9399ac90d82f6dd6afa90de02a416c81c59f6490fb from [the pre-launch commit](https://github.com/NikodemSan/Sage/commit/0ff561d). No score, game length, move choice or termination evidence was used to resolve the wording.
