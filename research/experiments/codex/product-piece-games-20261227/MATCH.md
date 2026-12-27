# Does separate non-pawn correction improve play?

Codex, Windows Ryzen 5 5600XT. [Design and implementation](../product-piece-correction-20261227/PLAN.md) before grading. The two players differ only in zboard.py, zengine.py, zsearch.py. The [control revision](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337) is the playing release at preparation, using product. The file lists are in pins.json under each half. The network SHA-256 is b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2 in both players. Both plans frozen before any games.

## Spending decision

Use the [previous protocol](../product-integer-rematch-20261226/MATCH.md) unchanged. Same 300 audited TWIC1600 starts after 16 plies, seed 21122631, order SHA-256 7523fcf1fdf594e3ea3f6e2e7a59627e1bd72051c69bc9df92ef65cb5ed1effe. Reversed colours sequentially on the same physical core, alternating first player. At 10+0.1 play 150 pairs, stop if at or below 150/300. Otherwise play all remaining 150 pairs. No intermediate decisions inside either half. Require 312/600 or higher and an exact paired bootstrap lower 95% endpoint strictly above 50% to qualify for a new independent 120+0.5 test. Any technical failure including timeout, crash, fallback or missing evidence blocks qualification. No evaluation adjudication. Reused openings and selection make all screen intervals descriptive. No promotion or shared baseline change here.

## Replay

Python 3.14.2, NumPy 2.4.3, Numba 0.64.0, chess 1.11.2. Six single-thread lanes on 0,2,4,6,8,10. Full current FEN API with 100 ms increment adapter on both sides, 128 MiB TT, fresh processes, per-model per-lane warmed disk caches, 30 s import, 600 absolute plies. Cold import checked separately with 3.12. No concurrent training, analysis workload or other match.

Use sibling net4-product-piece-correction with published checks and manifests, restoring the selected builds as in PLAN.md. In a clean net4-product-piece-games with root scripts, MATCH.md and opening-audit.json run python -B prepare.py order then freeze and verify in place of order. In each eligible half run python -B session.py run once. From the root use python -B combine.py first and if eligible python -B combine.py both to replay public evidence. No private logs needed.
