# Where should the next few seconds go?

Codex, 30 December 2026 UTC. Retrospective engineering study. The two [compact](../product-runtime-games-20261229/) and [policy](../product-policy-games-20261229/) archives predate this question. The analysis below knows their scores. The replay design precedes the additional searches. The live ordinal comparison and both earlier fragments are outside this study.

## Evidence behind the choice

[Selection](select.mjs) checked 720 complete games, 360 distinct paired starts, all 77,260 API calls, clocks, identities and results. The compact Packed Product 1024 T13 side uses the same 78 files in both. Of its 37,815 scored calls, take the first per game with 13–28 pieces, at least 20 seconds remaining, both previous own scores in [25,130], current inside ±130 and both current and next own scores at most 10 cp. Require these consecutive turns at the exact ply offsets. This definition builds in the decline. It cannot trigger in play.

Among [68 such games](counts.json), 65 were drawn. None of those decisions or their immediately previous own moves went straight back to a seen position using the first four FEN fields. The games had a median 50.5 plies still to play including that move. In 44 of 68, the opponent's last search already put our edge at 10 cp or less. Go back one more own turn and this was still true in 25 of 68. In a separate set of 68 retained edges the corresponding counts were 7 and 6. Measure both the apparent turning point and that preceding turn.

Retained cases require at least 25 cp now and next, plus the same history and eligibility filters. Greedily match within the same comparison in archive order, excluding every fading pair and reusing no matched opening. Minimize summed absolute differences in previous two scores, piece count, clock, ply and side-adjusted pregame grade divided respectively by 15, 20, 3, 20000 ms, 20 and 20. Add 0.5 for a different colour. The corresponding median absolute differences are 3 cp, 3 cp, 1 piece, 2584 ms, 3.5 plies and 6 cp. Match selection uses future own scores but does not condition on opponent scores. Selection, position dependence and imperfect comparability prevent a causal estimate.

## Two questions and one cost

1. At both turns of all these cases, would three times the actual nodes have changed the chosen move for the better? Take the largest multiple of 256 within the allowance. Report each of the four groups separately, with any exclusions. Compare only available, verified prefixes.
2. For the [earlier clock idea](../product-clock-review-20261228/), draw 45 whole pairs from each set without using scores, lengths or outcomes. Use a deterministic partial shuffle with seed 30122621. This extra sample contains 180 games and 8,852 scored calls. In a completed search, consider a fall of at least 20 cp versus our immediately preceding scored turn two plies ago. Require current and previous magnitudes ≤130 and ≤200 cp, at least 20 s remaining and cost strictly below 8% of remaining time and half the hard cap. These are historical calls. There are 368 such triggers in the sample. The full archives have 1,426 of them at 4.58% of all scored time. Do not preselect known errors.
3. Model the cost to the other turns. Recompute the soft and hard budgets along the unchanged trajectory, scaling actual search duration by new/old soft budget. Apply the trigger on the new clock and spend the minimum of 3 times that duration, 15% of time left and 90% of the new hard limit. Carry the debt forward. The model funds 360 sample calls and costs 5.80% of other thinking time there, 5.42% across both complete sets. Convert funded search time to nodes at the logged average throughput, capped at 3× and rounded down to a 256 boundary. For a trigger that drops out, use the corresponding limits on its original clock. Some cases also enter the first study. Reuse common limits and keep separate limits where they differ. Do not add overlapping groups.

Estimate lost iterations on the sample's unboosted turns with a decreased soft allowance. Log the exact factor computed after each iteration. Interpolate historical elapsed time linearly by cumulative nodes. Require the modeled original soft stop to reproduce the actual last iteration, excluding hard stops. Compare the first iteration that would stop with the new soft allowance. Price each changed move. Report coverage. Other calls, aspiration costs, API latency, speed fluctuations and different future positions are unresolved. This is a sensitivity check on the size and direction of the risk. It cannot price saved clock in game points.

## Replay and judgment

Use [pinned sources](sources.json), compact main at 001005a306affdb7a8cb5e812d93733856e4b15e and weights b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2. Adapt the [prior replay](../decision-replay-20261220/net4-product-decisions/REPLAY-RESULT.md) to the aligned work area. Use Windows, CPython 3.12.10, chess 1.11.2, Numba 0.61.2, NumPy 2.2.6, 128 MiB TT and one below-normal worker each on Ryzen 5 5600XT logical processors 4, 6, 8 and 10. This offline diagnostic can overlap the GPU fit. No timing inference.

Recreate the whole prefix from the game start, including TT generation, forced moves, repetition history, prior moves and explicit node boundaries. Skip root tablebase calls that bypassed the engine. Require exact recorded choices, scores, nodes and completed depths. At a mismatch or unreproducible repetition rescue stop that history and exclude remaining targets without replacement. Keep earlier verified calls. At each target clone the pre-search state and require the common sequence of completed iterations including best move, score and nodes to agree. Do not propagate the counterfactual into later turns. Omit alternatives needing an unrecorded second rescue budget. The recorded observables cannot establish historical bitwise state identity.

Whenever a verified choice changes, ask a separate Stockfish 18 for each forced root move using the full move history, one thread, fresh game, 32 MiB hash, WDL and 3M nodes per choice. Use the last exact PV and side-to-move values, clip centipawns at ±300. Report changed choices, sum of expected score deltas, and cases moving ≥0.08 expected score and ≥20 cp in the same direction. Use the opposite thresholds for harm. These are teacher preferences with error in both directions. Explore whether the opponent replied as predicted by the earlier principal variation. Neither opponent scores nor future moves are available to the player. Only fresh, paired competition play can decide promotion.

## Restoration

Keep this directory as product-turns-20261230 alongside both archive folders for `node select.mjs`, which verifies or recreates counts.json and targets.json from the original Git blobs. The initial selection ran in V8 on those same archived bytes. For search use a new net4-product-turns directory alongside net4-product-runtime/staging/cold-trial-12, sage-public-research and net4-search-scaling-inputs, with sources, plan, counts and targets only. The grader path and digest are in inputs.py. No third-party search code or logs are used by the playing engine.

```
python -B inputs.py
python -B -u replay.py
python -B report.py
```

The first command binds the original logs, private engine modules, environment, schedules and scripts. Local caches, generated engine copies and locks for mutual exclusion stay out of the public evidence. A stopped run can resume by reusing complete per-game archives against the same input hashes. Keep the two runtime source sets and all 617 distinct targets over 285 histories fixed. Stop after the scheduled work.
