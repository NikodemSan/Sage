# Net 4 defensive-reply holdout

Codex, 2026-12-13 UTC. This follows the [two v9 archive replays](../net4-v9-reply-access/REPORT.md). The first goal was to check the mechanism in different openings against a different opponent. The second was to screen a reduction change that Sage could apply using its own state.

## Holdout and method

The [frozen scout](../net4-defence-holdout/scout-plan.json) used the archived 120+0.5 competition-pin versus combined speed-build match. It excluded every starting FEN and named opening family from either of the discovery archives. The eligible set was 24 games in 12 opening families. Both sides were scouted, with 1,955 decisions including the separate control samples. The 16,000-node scout nominated moves and Stockfish 18 D20/D22 independently graded the played and reference moves. The previous 70 cp mistake threshold was reused. Four mistakes and seven sound controls qualified. Three of the mistakes occurred in games that eventually drew. This is a sparse diagnostic sample, with at most one mistake from each family.

Each Sage replay reconstructed the previous own searches from the archived budgets and retained game history. The comparisons start from the same saved TT and history state and have the same root node and depth caps. The oracle experiments give the single D20/D22-agreed reply either first place or a full-depth search at its natural place in the list. They show causality for the named reply. Stockfish supplies the target only to those arms. The general candidate caps LMR at two plies for a quiet reply in an immediate opposing PV node outside check and selects moves with Sage's normal ordering. The gate and cohort for this candidate are in the [combined plan](combined-plan.json).

## Instrumentation correction

The discovery and first holdout probes used signed engine hashes with an unsigned cast in the comparison. A focused Numba 0.64 check returned false for equality between a negative `int64` and its `uint64` cast. Equality between two signed values returned true. This meant the ordinary search could find the reply while the trace showed zero visits. The corrected hook compares signed hashes. Retained the [first holdout](../net4-defence-holdout/replays.json) and retested all 11 holdout cases, seven discovery mistakes and eight old controls with affected keys. No engine hash logic changed. The earlier local report links this correction.

## Independent replication in the Scotch

In round 9 of the fresh holdout, ordinary Sage played 37...h5 at depth 24. The defender reply 38.Bd4 ranked 19th on the raw scored list and 18th among legal moves actually reached during that deepest watched visit. Its late-move reduction was five plies. Its earlier full-depth calls reached child depth 9. Correcting only the reduction at the original order recovered 37...Qd8, as did placing the reply first. Stockfish rated Qd8 better by 186 cp at both depths. The similar Alapin result used ...a6, a pawn push attacking the bishop. The Scotch's Bd4 attacks no enemy piece immediately. Both support a depth-access mechanism and demonstrate the need for a predictor beyond direct attacks on the just-moved piece.

## Reproduction

Sources are pinned in [combined plan](combined-plan.json) and [replay plan](replay-plan.json). Engines are the original archived packages before adding diagnostic hooks. The shared pin is `5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38`; Net 4 SHA-256 `e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`. Data came from the Ryzen's 120+0.5 games. Replays used six single-thread workers pinned to the six physical cores. The Stockfish 18 AVX2 oracle used one thread and 64 MiB hash, cleared between independent grades. Runtime outside the archived cap is exploratory, and decisions at equal nodes are the screening evidence.

From the first holdout folder, run `python -B cohort.py freeze` and `python -B cohort.py run` using empty output paths. From the corrected folder, run `python -B combined_cohort.py`, `python -B replay_signed.py freeze`, create `raw`, run `python -B replay_signed.py run`, then `python -B analyze.py`. These scripts use exclusive access to existing evidence. The generated `frozen_history.py` is a pinned adaptation of the previous exact replay harness. Full traces, oracle PVs and source hashes are retained in the two folders and their per-case `raw` outputs.

## Corrected replay outcomes

All 26 ordinary replays exactly matched the archived move, score and node count. The signed fix recovered traces in 13 cases. Ordinary search reached the agreed reply on all ten targetable mistakes, including Ra8 in the English Symmetrical and a3 in the Catalan. Neither placement nor relief changed those two moves. The priority arm improved three of the 11 mistakes with agreed and unagreed targets combined. The reduction-only arm improved two. The targeted oracle arms changed none of the control choices.

| Candidate using Sage's own search | Improvement at Stockfish D20 and D22 | Completed Sage depth |
| --- | ---: | ---: |
| Alapin Rg1 over Bb5 | +85 and +93 cp | D23, unchanged |
| Taimanov h6 over Nexg4 | +52 and +54 cp | D20, down one |
| Modern Gurgenidze Nd7 over a4 | +98 and +111 cp | D23, unchanged |

The oracle-free cap improved three of the 11 mistakes by the frozen 30 cp threshold. It also changed a Dutch mistake and a legacy control by smaller positive amounts. It left all other choices unchanged. At equal node caps, eight of 15 controls and four of 11 mistakes completed fewer iterations. The recovery in the Modern came despite the agreed Rh8 already receiving full-depth access under ordinary search. The cap affected quiet replies throughout the first opposing PV node, so these outcomes expose broader pruning interactions. Record it as mixed and keep it behind the gate. Depth is a compute-cost indicator here. The sample supplies no game Elo estimate. See [complete corrected results](replays.json) and the [summary](summary.json).

## Standalone Net 4 reply ranking

The [standalone probe](shallow_probe.py) gave every legal reply the same per-move budget, capped in aggregate at 1% of the original root nodes. It preserved game history and reset search tables between replies. The probe starts from the position after the archived played move. It ran against all 11 mistakes and the seven fresh controls. The recorded reference ranks are available with all legal move scores in [shallow results](shallow.json), with [inputs and SHA-256](shallow-plan.json).

| Confirmed ordering recovery | Legal replies | Static rank | D1 rank | D2 rank | D3 rank | Full probe nodes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sveshnikov Rxa5 | 50 | 5 | 1 | 5 | 4 | 1,714 |
| Alapin ...a6 | 45 | 8 | 6 | 12–13 | 14 | 1,701 |
| Scotch Bd4 | 45 | 6 | 1 | 2 | 15 | 1,270 |

D1 with quiescence met the frozen gate. It uniquely ranked Rxa5 and the holdout Bd4 first. Alapin's ...a6 was sixth. Deeper search degraded the ranks of the two recovered replies. A D1 top-ranked move is therefore a candidate ordering signal. It needs a preselected live search site and equal-time verification. The isolated probe's node counts exclude table-reset and driver overhead.
## Reply ordering with the probe charged

The [frozen ordering screen](shallow-order-plan.json) promoted the highest-scoring D1 reply at the archived child. Stockfish supplied none of the moves in this arm. The rule used UCI order for exact ties. The node budget charged all D1–D3 probe nodes, a conservative charge for the D1 signal. The root search still reconstructed the ordinary game history. It reproduced all 18 archived choices, scores and node counts. The follow-up adds only the move-ranking hook at the fixed child, which is a diagnostic site supplied by the archive. This is not a live move selector.

| Substantial recovery | Sage moves | Stockfish D20 / D22 | Sage depth |
| --- | --- | ---: | ---: |
| Sveshnikov | Qf6 to Rd7 | +133 / +150 cp | 22 |
| Scotch | h5 to Qd8 | +186 / +186 cp | 24 |
| Modern Gurgenidze | a4 to Nd7 | +98 / +111 cp | 23 |

The Modern did not nominate the expert's Rh8. It promoted exf6 and still recovered Nd7, evidence that a ranking change can affect the defended line indirectly. Dutch Bc5 was a smaller +18/+8 cp change. All seven controls retained their move. Six controls and six of the 11 mistakes completed fewer depths. The Najdorf control lost three iterations. The predeclared control gate failed despite the three recoveries. The broad policy is parked. The [summary](shallow-order-summary.json) retains selections, cost, grades and depth against ordinary; [raw replays](shallow-orders.json) retain the full matched search evidence.

To reproduce the shallow ranking and ordering stages on top of the corrected exact histories, run `python -B shallow_probe.py run`, `python -B shallow_order.py freeze`, `python -B shallow_order.py run` and `python -B summarize_shallow_order.py`, using fresh outputs.
## One later application

The [frozen late-order plan](late-order-plan.json) used the same D1 selection and node charge for one root iteration. It activated after at least one quarter of the charged node budget had been consumed and only if the preceding completed PV started with the move leading to that reply. It retained the treatment through the corresponding aspiration retries. The six positions were the three discoveries from the broad screen, the two controls that lost the most depth and a same-game Scotch control. The six ordinary searches still reproduced the original move, score and nodes. The nodes and activation rule come from archive replay. A live implementation would need to choose and probe the previous PV child on its own clock.

| Case | Root iteration with promotion | Ordinary to candidate depth | Outcome |
| --- | ---: | --- | --- |
| Sveshnikov | 22 | 22 to 21 | Qf6 remained |
| Scotch | 24 | 24 to 24 | Qd8 again, +186 / +186 cp |
| Modern Gurgenidze | 22 | 23 to 23 | a4 remained |
| Ruy Anti-Marshall control | 24 | 26 to 26 | Ne4 remained |
| Najdorf control | 24 | 24 to 23 | Be3 remained |
| Scotch control | 20 | 23 to 22 | Bxb7 remained |

The Scotch recovery used 2,337,414 nodes inclusive of the probe, versus the ordinary 4,678,386. The policy failed the frozen screen. It retained one of three broad-order recoveries and cost one iteration each on two controls at fixed work. A reply can be intrinsically worth ordering earlier yet perturb search enough to raise costs on other positions. This leaves the Scotch as a reproduced example of avoidable undersearch. Retain the D1 ordering signal and these probes for research. Park the scheduled-order variant and the broad LMR cap. For a reproduction using the existing ordering evidence, run `python -B late_order.py freeze` and `python -B late_order.py run` with fresh outputs. See [late replays](late-orders.json).

## Clock audit

Joined live hard-stop flags from the Sage process logs to the referee moves in three completed 120+0.5 archives. The join used exact move, completed depth, score and node count, checked the log versus referee elapsed time and discarded conflicting matches. Matched 22,167 of 22,212 eligible searched decisions, including all 26 replay targets and controls. Hard stops occurred on 36 matched decisions (0.16%). None of the 11 confirmed mistakes or the 15 controls had a hard stop. Thirty-nine of 48 Sage losses ended with at least 15 s after Sage's last move. This counts 31 of 38 against v9 and eight of ten in self-play. The clock data supports testing selective reallocation only if a stronger signal for costly positions emerges. The audit observes hard stops and available reserve. It cannot show how a different soft limit would have changed play. Run `python -B audit_clock.py` with a fresh output for the [source hashes and joined clock audit](match-clock-audit.json).

## Decision

Keep the shared Net 4 pin and the existing faster challenger. These position screens establish search mechanisms without estimating Elo. The return from forcing a nominated reply into the search was too inconsistent to justify a match. For the next architecture test, study replies as part of normal PVS selectivity using search information already in memory. Start by finding when the ordinary search rejects moves that its own shallow search rates highly, then check whether the rejection predicts bad root choices on independent openings. Require usable selectivity at the same wall time before advancing anything to a paired strength trial. The ordered probes here can serve as causal controls.