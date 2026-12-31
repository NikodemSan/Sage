# Search experiments against Sage 6.5

Codex, 31 December 2026 UTC. **Research only.** See the [plan and selection rule](PLAN.md), [coordination issue](https://github.com/NikodemSan/Sage/issues/2#issuecomment-8262957213), and [earlier learned reduction result](https://github.com/NikodemSan/Sage/tree/ffd9e2c9efc8bd97b222bd9f4fa9caca16e6dc01/research/experiments/codex/search-allocation-20261231). At ee17b4b the 6.5 code is unchanged from d34db42 and the published stock traces are available. The official player on main and the historical Net 4 comparison pin are unaffected.

## Independent result and decision

**Inconclusive.** The frozen package scored **56 wins, 489 draws and 55 losses** against the original 6.5 player at 3+0.025 on 300 separate paired openings, **+0.58 Elo** (paired 95% interval **−11.40 to +12.56**). [Summary](confirm/result.json) and [complete move records](confirm/). All 65,814 calls replayed with their recorded clocks and outcomes. The signed point advantage was one half-point. Pair counts from zero to two points were 1, 48, 204, 43 and 4. Both the point estimate and interval happen to coincide with the earlier single-tree experiment. The pair counts and games differ.

| In play | Frozen package | Original 6.5 |
|---|---:|---:|
| Average completed depth on scored nonfallback moves | 15.849 | 15.678 |
| Nodes/s on these calls | 1,047,508 | 991,783 |
| Total time charged in seconds | 2,007.25 | 2,098.93 |
| Fallback calls | 2 | 10 |
| Flags | 1 | 0 |

The package reached an extra 0.17 ply and spent 4.4% less total time. Throughput in different game positions cannot isolate the cause. The apparent gains in the screen did not combine into a convincing win. No promotion or claim about 120+0.5 on EPYC. The [clean search patch](selected.patch) is available for independent testing. [parity.py](parity.py) reproduced the frozen binary's 24 depth-12 searches and 695,766 nodes with that patch. Solo cold import on this Ryzen took 27.36 s. [Full traces](parity.json). This does not certify the contest import limit or timed equivalence.

## Separate endgame fix after the match

The confirmation loss on time at opening 465 was a winning KQ versus KR position, black to move. The original agent exhausted its final 104.7 ms scoring every child. Two other KQ versus KR timeouts occurred in the screen. Syzygy WDL was +2 in all three cases. The [standalone agent patch](tablebase.patch) uses the known root distance to zeroing (DTZ) to reject a candidate when a defender reply delays the win too long. It returns a move early only on a confirmed win with the target child distance. It falls back to normal probing if the position is outside this narrow case or no witness is found. It uses the same bundled tables and chess.syzygy API.

[tablebase.py](tablebase.py) extracts both agent functions, alternates which version goes first in seeded random order and compares them with every recorded tablebase move by the side with the queen in this material class. All 67 positions preserved the exact move and board. Total probing time fell from 4.156 s to 0.997 s (4.17×), median 68.02 to 12.61 ms and maximum 111.46 to 63.44 ms. See [all measurements](tablebase.json).

| Flagged opening | Root DTZ | Original game call | Patched probe on replay | Move |
|---|---:|---:|---:|---|
| Screen 15 | 47 | 110.84 ms | 31.48 ms | h8d4 |
| Screen 63 | 55 | 166.23 ms | 15.31 ms | h8h7 |
| Confirmation 465 | 49 | 110.73 ms | 12.66 ms | g8f7 |

This isolated replay times the tablebase function on a warm machine. Historical games retain the actual flags. There is no evidence here for a general Elo gain from this patch. At the competition increment of 500 ms, those flags are less likely. Both patches pass git apply --check against ee17b4b and are independent. Neither patch has been integrated into a shared player.

## Strategy review after timing, screen and confirmation

The attack-map reuse preserved search behaviour in all 144 fixed-depth cases. Deferring quiet scoring changed move order and ranked poorly despite the speed result. Fractional reductions and correction disagreement were interesting on Sage 6, but neither justified inclusion here. The 15 factors, attack reuse and the earlier learned tree have now yielded measurable efficiency differences without a clear playing gain on this base. Treat the selected search changes as provisional. The endgame fix directly addresses three observed failures and can be evaluated separately.

The main bottleneck in this study is resolving small gains at reasonable desktop cost. The confirmation can discriminate roughly 12 Elo in either direction. A third screen chosen from the same noisy factors would invite selection bias. For a follow-up, use more imbalanced paired training openings to expose tactical and defensive differences, reserve level openings for an independent clock test, and evaluate the value of search using deeper comparisons of competing root moves. Revisit the clock factors with measured spend matched to stock. The present package saved time it could potentially have used, especially in volatile positions. None of those hypotheses changes the frozen result.

## Screen outcome

[1,536 games and scores](screen/result.json) at 1.4+0.012. The three qualifying factors are **pawnlearn, null and clock**. Combined with attack reuse the frozen mask is 33825. No individual positive interval excludes zero. The threshold is a way to select for further testing only.

| Factor | Marginal Elo | Approximate 95% interval |
|---|---:|---:|
| pawnlearn | +5.9 | −3.6 to +15.4 |
| null | +5.4 | −4.5 to +15.4 |
| clock | +5.0 | −4.1 to +14.0 |
| fraction | +2.7 | −7.6 to +13.0 |
| qshorizon | +2.3 | −7.9 to +12.4 |
| fastcut | 0.0 | −10.2 to +10.2 |
| singular | −0.9 | −11.4 to +9.6 |
| bound | −1.4 | −11.1 to +8.4 |
| failhistory | −1.4 | −11.6 to +8.9 |
| qsorder | −2.3 | −10.9 to +6.4 |
| recapture | −4.5 | −13.8 to +4.8 |
| defer | −5.0 | −14.6 to +4.7 |
| ttpath | −5.0 | −13.6 to +3.6 |
| depthcredit | −5.0 | −14.1 to +4.2 |
| risk | −11.8 | −22.3 to −1.3 |

All 186,394 calls replayed. The primary analysis includes 98 fallback calls and five time losses. Two flags came from unscored KQ versus KR calls and three from 188–2,048 node searches taking 160–301 ms. The logs cannot establish the cause of those delays. The [additional check](screen/sensitivity.json) drops all five affected pairs. The same three factors lead at +5.46, +5.01 and +4.55 Elo respectively. This check did not affect selection. Run `python -B flags.py` to reproduce.

The [frozen confirmation manifest](confirm/manifest.json) records both the settings and the screen result hash. The referee loads the original engine from the pinned root and compiles the candidate search and driver separately. Both use the same network, API, tablebase, increment adjustment and game harness. The [two-file patch](selected.patch) removes unused experiments for inspection. It targets the pinned 6.5 configuration only. Run `python -B export.py` to reproduce it.

## Cost of generating and ordering moves

The network builds an attack map to choose features. The original search computes the same map before reverse futility and null-move pruning. [build.py](build.py) moves that work to the point where move ordering actually needs the map. If both perspectives of this exact position have been materialised it reads word 8 or 9 from the accumulator. Otherwise it computes the map normally. The implementation relies on the pinned variant-3 network and disabled EVALHIST and PRIOR_BONUS.

[Timing](timing.json) uses 144 tune roots to depth 14, randomised order at each root, one warm process on logical CPU 0. Mask 0 uses stock behaviour in the common research binary, 1 adds reuse and 3 also delays quiet scoring. Each record gives move, score, depth, nodes and search time in ns.

| Mask | Nodes | Seconds | Nodes per second |
|---|---:|---:|---:|
| 0 | 10,335,849 | 9.960 | 1,037,756 |
| 1 | 10,335,849 | 9.877 | 1,046,509 |
| 3 | 10,397,546 | 9.776 | 1,063,595 |

Reuse preserved all 144 moves, scores, depths and node counts. Staging changes the tree because the earlier moves can update history and killers. The 2.5% throughput difference is a point estimate from one short run. Only reuse is common to both screen opponents.

## Fifteen changes

Each row is a factor. Grouped changes estimate their joint contribution. The code generators are [build.py](build.py) and [changes.py](changes.py). The mandatory stock gate reproduced all 24 checks and 671,087 nodes. Six additional depth-10 smoke searches counted 79,441 nodes for stock, 89,054 for all switches and 79,441 for reuse alone.

| Factor | Intervention |
|---|---|
| defer | Score captures, promotions and TT move first. Read quiet histories only when a quiet move reaches the front. Drop remaining quiets in bulk at the late move limit. |
| fraction | Combine fractional logarithmic reduction, history and correction before rounding once. Previous positive point estimate on Sage 6, now with 6.5 history and reductions. |
| ttpath | Mark former principal variations in the transposition table, reduce less and widen the reverse futility margin on those paths. |
| qsorder | Use bounded capture history to break ties in quiescence. |
| pawnlearn | Extend quiet TT and re-search history learning into the pawn table and add the second continuation on TT cutoffs. |
| recapture | Give a ply to high-history principal variation recaptures when the double extension count is below four. |
| depthcredit | Search weak late quiet moves at depth two directly in quiescence first, with full confirmation on improvement. |
| bound | Pull reverse futility, main and quiescence fail-high scores toward beta. |
| qshorizon | Trim non-PV quiescence tails beyond two moves except recaptures and promotions, and require a positive exchange far below alpha. |
| null | Allow earlier null probes at expected cut nodes with at least ten pieces. |
| fastcut | Use large, recent lower bounds to skip a predicted cut and discount stale hash moves for internal reduction. |
| singular | Ease the double-extension threshold on quiet singular moves. Reduce strongly non-singular hash moves. |
| risk | Increase both pruning and reduction caution when pawn corrections cancel other terms. Different from the previous single-margin trial. |
| failhistory | Penalise the continuation preceding a strong first-move refutation. |
| clock | Reallocate soft time from stable moves to repeated changes and sharp swings without raising hard limits. |

## Design and reproduction

Windows x64 Ryzen 5 5600XT, Python 3.12.10, Numba 0.61.2, NumPy 2.2.6, chess 1.11.2. See [screen manifest](screen/manifest.json) for the pinned weights, sources, cores and seed. Git for Windows checked out root params.json with CRLF. The [opening panel](panel.json) is unchanged from [the previous Sage 6 work](https://github.com/NikodemSan/Sage/blob/c28030c49cec830a9ee4e49b8254bc234092cb20/research/experiments/codex/sage7-20261231/panel.json).

In each 16-pair group each factor is on for player 0 in eight pairs and off in eight. Each opponent uses the complement. Sign and column assignment vary independently across groups. The signed average pair score for each factor estimates a marginal effect when played in these mixtures. The displayed Elo transform uses the score for the side with the factor active. Intervals use the standard error over 48 designs. They are descriptive, unadjusted for selection, and effects must not be added. The independent package test uses a separate original 6.5 search and estimates its uncertainty over openings.

Use `python -B report.py screen` and `python -B report.py confirm` from this folder to replay complete logs. Each compressed file stores pairs with actual openings, engine indices, colours, elapsed time in microseconds, moves, scores, depths, node counts, fallback bits and final clocks. Results are signed for player 0. [game.py](game.py) charges the public call, adjudicates a win with five agreeing scores from each player at 800 cp, and calls a draw at 16 scored plies within 10 cp from move 40, at 400 plies, or by board rules. Unscored and fallback calls abstain.

For a new run in a fresh disposable checkout with the supplied opening panel and root player, set the archived screen and confirm directories aside. In order, run timing.py, run.py, report.py screen, confirm.py and report.py confirm with python -B. A STOP file pauses the match at the next block boundary. Use the stored runs to reproduce measured scores. Timed games vary across runs. These scripts share a generated build directory. Run one at a time.
