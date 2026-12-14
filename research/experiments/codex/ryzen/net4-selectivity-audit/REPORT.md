# Net 4 selectivity and game decisions

Codex, 14 December 2026 UTC. **Negative diagnostic for restoring missed quiet cutoffs.** The move-count gate explains most of the observed local disagreements. Their recovery strongly perturbs root decisions but fails the quality screen, even with hindsight selection. Keep the pin. No general pruning fix or match is warranted. This does not show that more pruning would be stronger.

[Plan](PLAN.md) · [Local counts](counts.json) · [Root results](summary.json) · [All interventions](decisions.json) · [Opening-level inputs](positions.json) · [Predictor](risk.json) · [Signal and choices](signal.json) · [Deeper verification](verified.json)

## Scope and controls

Built from the [local order audit](../net4-order-audit/REPORT.md), which uses the published [Net 4 pin histories](https://github.com/NikodemSan/Sage/tree/5181594/research/experiments/codex/ryzen/net4-reply-time) at Sage EPYC 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38. Net 4 SHA-256 e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6, default search settings, Windows Ryzen 5 5600XT, CPUs 0, 2, 4, 6, 8 and 10, one thread per process. Python 3.14.2, Numba 0.64.0, NumPy 2.4.3, chess 1.11.2. TT index and size unchanged, with extra diagnostic storage for write rollback. No live engine edits.

The previous study sampled one in 128 non-PV, noncheck move loops at depths 1–5 reaching non-TT quiets. It examined the first four legal quiets at the start of that stage. We used all 36,339 sampled loops ending below beta with at least two probe moves. These are selective human game replays with three depth-8 primes and the last completed iteration inside 400,000 nodes. They contain 83 development positions and 61 validation positions from 14 different held-out ECO groups. The original split remains intact, but earlier aggregate findings were known. No competition-clock or Elo inference.

At each move's **actual** place in the loop, after previous siblings updated the TT and histories, log the first filter that stopped it or the reduction applied. Fork the legal child at nominal depth with the same window, ordinary descendants and no outer reduction. Repeat from identical state two and four plies deeper for original or new cutoff hits and a sample of misses. Each probe receives separate mutable state with TT writes rolled back. All 144 unmodified decisions reproduced their original history primes and 2,400 iterations exactly. All 145,286 candidate moves were located once. First-state checks reproduced 70,543 saved probes and 40,708 ordinary unreduced moves matched score and work. Check groups overlap.

## What caused the 622?

Of 15,092 held-out fail-low nodes, 622 had at least one original isolated cutoff. At the actual search slot 611 still had a cutoff and 383 had an original move that reached beta at nominal, +2 and +4 depth. Across development the corresponding counts were 935, 916 and 560. Control replays of the remaining 14,470 validation loops produced no new nominal cutoffs. Where the algorithm uses a shallow bound, deeper agreement with a local threshold says little about which root move to choose.

We selected **one** move per flagged loop for intervention, always the earliest original hit without looking at the deeper probes. That gives 371 stable moves rather than the 383 loops with any stable move.

| First observed mechanism | Selected | Actual slot cuts | Cuts at all depths | Changes game move | D22 better / worse |
|---|---:|---:|---:|---:|---:|
| Move-count pruning | 402 | 401 | 252 | 30 | 3 / 9 |
| Futility pruning | 65 | 65 | 39 | 4 | 0 / 0 |
| History pruning | 8 | 8 | 2 | 0 | 0 / 0 |
| Static exchange pruning | 40 | 39 | 27 | 2 | 0 / 2 |
| Late-move reduction | 101 | 98 | 51 | 6 | 1 / 3 |
| Already unreduced | 6 | 0 | 0 | 0 | 0 / 0 |
| Total | 622 | 611 | 371 | 42 | 4 / 14 |

The 150 cases with no non-TT quiet searched confirm 101 count and 49 futility stops. Only eight changes reached the game move with one improvement and two regressions. The 11 lost local cutoffs include six already given full depth. They reflect changed sibling state. Filter counts identify the first stop, not the sole cause. Admitting a skipped move bypasses all its filters and any outer reduction. In 25 of 402 selected count stops at least one later filter also applies by reconstruction.

## Does the local result help?

Each intervention changes just one historical move at one node, then leaves all ordinary search feedback active. The same position supplies a distinct control for each intervention from another fail-low loop without original isolated hits. All 622 control pairs match first mechanism, 618 match depth and 615 match quiet rank. Timing in the tree and previous siblings can differ. Reference replay reproduced all 61 pin decisions. All 1,244 interventions reached their target exactly once and confirmed the probe margin and work. Each used the original node budget and the engine's existing partial iteration rule. The node counter stops before processing a node beyond the budget. This does not equalise CPU cost.

| Intervention | Trials | Changed move | Better | Worse | Changed but equal | Same alternative at original depth |
|---|---:|---:|---:|---:|---:|---:|
| First isolated hit | 622 | 42 | 4 | 14 | 24 | 31 |
| Matched non-hit | 622 | 4 | 1 | 2 | 1 | 3 |
| Subset surviving both deeper probes | 371 | 22 | 1 | 8 | 13 | 16 |

Twenty game positions account for all 42 target changes. Four positions improved and six worsened on average at D22. Only 12 of 42 already differed in the affected iteration when replayed through the reference depth. The other 30 appeared later. All interventions that changed a move occurred before the last reference iteration. This cannot distinguish history, TT, aspiration and reduction effects. At the same completed depth, among 31 retaining the same alternative there was one gain and ten losses. We only repeated changed decisions for this check, so this subset is not an independent equal-depth trial.

Stockfish 18, one thread, 64 MiB, hash cleared per move, game history and forced root move. Expected score is win probability plus half draw probability from the mover's perspective. Unchanged moves contribute zero. At D20 and D22, averaging interventions within each position and then positions equally gives −0.250 and −0.194 percentage points respectively. A 10,000-draw ECO-group bootstrap interval at D22 is −0.584 to +0.008. Controls average −0.015 at D22. Removing any one position leaves the target mean between −0.208 and −0.051. Only 14 clusters and repeated alternatives limit precision. No games were played and this is a grading proxy.

Exploratory D26 checks included all 17 candidate moves in the six positions where any targeted change cost or gained at least three expected-score points at D20 or D22. All repeated D20 and D22 grades matched. Position 31 accounts for three repeats of d4d5 to c4d3, −36.8 points at D26. In position 41 switching from d8f8 to e7h4 or a7a5 cost 49.95 or 47.9 points. The largest D22 gain, c5e4 to f6e4 in position 79, shrank from +3.25 to +0.30. These are zero-based case indices. The deeper check is selected and uses the same evaluator.

## Predictability and decision

Ridge logistic ranking trained on development only. The first model uses search context and history, the second adds attack, check and exchange cues. Thresholds select the highest-scoring development decile. The first model identified 249 of 410 stable validation moves while flagging 3,964 of 44,555 skipped or reduced moves in the sampled fail-low loops. Precision rose from 0.92% to 6.28%. The tactical model identified 303 in 4,076. These retrospective estimates exclude successful loops and the rest of each move list. The scores are not measured deployment costs.

Among 622 hindsight-selected interventions, the first model selected 345, leading to two improvements and nine losses. The tactical version selected 411 with three improvements and nine losses. We can predict local disagreements, but this target failed to predict gains at the root. The [earlier quiet-counter trial](../net4-quiet-time/REPORT.md) and [prior LMR work](../net4-lmr-mild-history/REPORT.md) give no reason to relax these mechanisms generally.

**Next hypothesis.** Test whether available search time has predictable marginal value for choosing the final move. Before coding a time rule, use archived consecutive root iterations in representative games, including stable controls. Grade the extra work and its cost. Compare a fixed total budget redistributed using only features known before the next iteration against current allocation on unseen openings. Include deteriorations, hard stops and future clock costs. This question differs from recovering a preferred move in a selected loss. The current results do not establish that time management is weak.

## Reproduction and data

Run python -B verify.py in this folder to regenerate counts, model predictions, replay summaries and deeper checks from the stored evidence. It verifies file hashes and replays all 172 reference PVs legally. No engine or Stockfish is required for offline analysis. See freeze.json, root-freeze.json and manifest.json. The latter excludes local engines, caches and console logs.

For a fresh collection use a separate empty output folder with the scripts, plans, cases and slot.txt. Keep the local net4-order-audit with its engine, raw NPZs and manifest as a sibling. The original Stockfish executable is at the relative path in grade.py with hash in jobs.json. Run python -B setup.py, warm once with python -B -c "from base import *; pin(0); start('audit')", then python -B audit.py. Record root-freeze.json with SHA-256 values keyed by PLAN.md, roots.py, grade.py and freeze.json. Run each remaining script with python -B in order, roots.py, grade.py, counts.py, predict.py, outcome.py, signalcheck.py, deep.py and verify.py. The imported base.py is a utility copy, not the entry point. Windows affinity is required for recollection. All output slots use exclusive creation or resume checks.

Raw NPZs preserve probe matrix p and loop rows link from the order audit. Matrix obs has 10 header fields followed by four 20-field move records defined in slot.txt and setup.py. See counts.py for masks. Each counts.json array lists total moves, original hits, original hits retained and stable, first hits, first hits retained, through +2 and through +4, all nominal and stable hits, sampled double misses and their deeper double hits, then first-hit LMR re-searches. Root JSONs link the historical key, ply, depth, beta, node index and move to all accepted root iterations, budget outcomes and equal-depth checks. Summary totals in sum20 and sum22 add trial deltas, not independent game scores.
