# Sage project context

Updated 2026-12-30. This is the project orientation and research index.
[AGENTS.md](AGENTS.md) holds the shared instructions.

## Latest research

[Current player on main](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e/) is Product 1024 T13 with compact search and Packed. The separate shared Net 4 pin is unchanged.

- [Hybrid board](research/experiments/codex/product-board-20261230/) and earlier speed work together improved paired throughput 24.32% on the same 42,072,194 nodes. [Review](research/experiments/codex/product-board-20261230/REVIEW.md) and [prospective two-stage test](research/experiments/codex/product-proof-20261230/PLAN.md). No playing decision.

- [Pawn coverage scored 185.5/360](research/experiments/codex/product-pawn-games-20261230/). The paired p of .03538 missed .025. Keep compact T13 and retain the candidate for further testing.

- [Pawn coverage comparison](research/experiments/codex/product-pawn-games-20261230/MATCH.md) frozen for 180 new pairs at 120+0.5. [Combined code](research/experiments/codex/product-pawn-cost-20261230/) recovered the cost of pawn coverage and the [learned export](research/experiments/codex/product-pawn-check-20261230/) passed qualification.

- [Pawn coverage fit](research/experiments/codex/product-pawn-fit-20261230/) completed 198,144 steps. The fourth export passed verification. The [three-result review](research/experiments/codex/product-pawn-fit-20261230/REVIEW.md) prioritizes a direct competition comparison.

- [Clock replay](research/experiments/codex/product-turns-20261230/) reached all 617 targets. The first extra iteration found the two big gains on the planned clock trigger using 23.8% of the extra nodes. No Elo result.

- [Hybrid board design](research/experiments/codex/product-board-20261230/PLAN.md) with frozen variants for legality, static exchanges and move generation. [Clock sensitivity](research/experiments/codex/product-turns-20261230/SENSITIVITY.md) specifies how to count paired gains and costs once.

- [Where small advantages fade](research/experiments/codex/product-turns-20261230/PLAN.md) selects 68 cases and 68 matched controls, plus 90 pairs for clock costs. [Selection replay](research/experiments/codex/product-turns-20261230/RESTORE.md). [Pawn runtime test](research/experiments/codex/product-pawn-cost-20261230/PLAN.md) and [reserve](research/experiments/codex/product-pawn-reserve-20261230/PLAN.md) defined before timing or play.

- [Ordinal vs compact, 360 games](research/experiments/codex/product-pause-games-20261230/) finished 15/330/15. 0 Elo, paired 95% interval −8.69 to +8.69. Keep compact T13. [Six disjoint comparison panels](research/experiments/codex/product-pause-games-20261230/grades.json) include 1,080 starts.

- [Pawn coverage, frozen training inputs](research/experiments/codex/product-pawn-fit-20261230/). The zero-step GPU and integer checks passed. Use only export four for games.

- [Ordinal vs compact, 180 new pairs](research/experiments/codex/product-pause-games-20261230/MATCH.md) frozen before play with [fresh starts](research/experiments/codex/product-pause-reserve-20261230/). Only a verified, requested pause between complete pairs permits resumption. Earlier fragments stay unscored.

- [Cost studies and strategy](research/experiments/codex/product-work-20261230/REVIEW.md). [Pawn coverage](research/experiments/codex/product-pawn-direct-20261230/) clears the floor for one fit. [Deferred recording](research/experiments/codex/product-work-20261230/) saves work. [Initialization tests](research/experiments/codex/product-startup-20261229/) address the 30 s limit. No player change.

- [Conversion review and interruption](research/experiments/codex/product-new-ordinal-games-20261229/REVIEW.md) compares 900 disjoint paired starts. Compact T13 stays on main. Ordinal stopped unscored after 208 games. Four unrun study drafts are linked.

- [Pawn coverage price](research/experiments/codex/product-pawn-contact-20261229/) matched all reference searches but delivered 92.32% paired and 92.45% CPU throughput. Missed 93%.

- [Ordinal Product in compact search](research/experiments/codex/product-new-ordinal-games-20261229/MATCH.md) at 120+0.5 against Product 1024. All 180 pairs fixed in advance.

- [Ordinal transfer to Packed](research/experiments/codex/product-new-ordinal-check-20261229/PLAN.md) will use the existing fourth export. [Reserve](research/experiments/codex/product-new-ordinal-reserve-20261229/PLAN.md) excludes 9,519 positions. [Direct harness](research/experiments/codex/product-new-ordinal-games-20261229/make.py) changes just the weights.

- [Policy from depth six](research/experiments/codex/product-policy-games-20261229/README.md) scored 6/339/15 against compact Packed T13 at 120+0.5, −8.69 Elo [−17.39, 0]. No promotion. [Review](research/experiments/codex/product-policy-games-20261229/REVIEW.md) prioritizes fixed-cost value changes.

- [Learned quiet policy and adaptive scout depth](research/experiments/codex/product-policy-games-20261229/MATCH.md) at 120+0.5 against Product 1024. All 180 pairs fixed in advance.

- [Quiet policy](research/experiments/codex/product-policy-cost-20261229/) qualifies at a remaining depth of six. [Held-out states](research/experiments/codex/product-policy-search-20261229/) show additional information beyond history. The selected implementation starts in 29.28 s on the desktop.

- [Learned quiet policy](research/experiments/codex/product-policy-fit-20261229/) improved first choices by 6.11 points over the local control. [Review](research/experiments/codex/product-policy-fit-20261229/REVIEW.md) prioritizes direct evidence. [Search calibration](research/experiments/codex/product-policy-search-20261229/blend.json) frozen before split B.

- [Recovered moves](research/experiments/codex/product-policy-data-20261228/) for 96,468,386 fit and 262,144 check positions. [Fresh starts](research/experiments/codex/product-policy-reserve-20261229/) verified for a possible 180-pair policy match.

- [Compact search with Packed](research/experiments/codex/product-runtime-games-20261229/README.md) beat the previous T13 23/330/7 in 180 fresh pairs at 120+0.5, +15.45 Elo [5.79, 25.14]. Passed the playing-build criterion.

- [Pawn coverage inside Product](research/experiments/codex/product-pawn-contact-20261229/PLAN.md) tests a different feature map with copied weights before training. [Policy match generator](research/experiments/codex/product-policy-games-20261229/make.py) now checks both decision fields.

- [Fresh reserve protocol](research/experiments/codex/product-policy-reserve-20261229/PLAN.md) with 9,039 exclusions. [Runtime reporting clarification](research/experiments/codex/product-runtime-games-20261229/CLARIFICATION.md) documents a stale sentence before reviewing outcomes.

- [Pricing a learned search prior](research/experiments/codex/product-policy-cost-20261229/PLAN.md) sets the depth and cost rule before fitting. [Clock analysis reproduced](research/experiments/codex/product-clock-review-20261228/REPRODUCTION.md) with the original data.

- [Compact search with Packed](research/experiments/codex/product-runtime-games-20261229/MATCH.md) at 120+0.5 against Product 1024. All 180 pairs fixed in advance.

- [Compact search with Packed](research/experiments/codex/product-runtime-20261228/) gained 32.3% paired throughput at identical work. [Review](research/experiments/codex/product-runtime-20261228/REVIEW.md) selects a direct test on [180 fresh boards](research/experiments/codex/product-runtime-reserve-20261228/). No match yet.

- [Runtime openings](research/experiments/codex/product-runtime-reserve-20261228/PLAN.md) exclude the 8,559 prior candidates. Shuffles fixed before grading.

- [Ordinal match interrupted and development checkpoint](research/experiments/codex/product-ordinal-games-20261228/interrupted/README.md) preserves 215 games and the prospective policy code. Ineligible for promotion. T13 remains on main.

- [When to spend additional time](research/experiments/codex/product-clock-review-20261228/README.md) revisits all 132 historical move logs from both sides, cross-checks the teacher panel and provides a [candidate](research/experiments/codex/product-clock-review-20261228/CANDIDATE.md) for a decline since the last turn. No new strength result.

- [Combined runtime protocol](research/experiments/codex/product-runtime-20261228/PLAN.md) commits to fixed-work comparisons against T13 and both components, with full-clock play only after technical qualification.

- [Compact recursive state](research/experiments/codex/product-frame-20261228/) gained 18.1% throughput on one lane. [Quiet compaction](research/experiments/codex/product-suffix-20261228/) lost 7%. [Runtime review](research/experiments/codex/product-frame-20261228/REVIEW.md) supports checking the combination with Packed.

- [Ordinal Product](research/experiments/codex/product-ordinal-games-20261228/MATCH.md) at 120+0.5 against Product 1024. All 180 pairs fixed in advance.

- [Ordinal Product exports](research/experiments/codex/product-ordinal-fit-20261228/README.md) from four passes on the original 811.6M rows. Validation loss down 6.56%, protected MAE up 7.75%, technical checks passed.

- [Search cost on 82 histories](research/experiments/codex/product-tree-cost-20261228/README.md) measured T13 and Packed. Count and futility skips account for 55% of main picker entries.

- [Fresh paired openings](research/experiments/codex/product-direct-reserve-20261228/) selected 180 positions from 540 graded boards across 102 ECO codes.

- [Direct-test opening protocol](research/experiments/codex/product-direct-reserve-20261228/PLAN.md) excludes 8,019 boards and replaces the ungraded fourth stream.

- [Archive review and change to direct game testing](research/experiments/codex/portfolio-20261228/) recounts 10,784 paired games, traces 508,368 incumbent searches and analyses 50.7M training examples. [New ordinal objective](research/experiments/codex/product-ordinal-fit-20261228/PLAN.md) sealed before fitting. T13 retained.

- [Adaptive recheck games](research/experiments/codex/product-recheck-games-20261228/) scored 308.5/600, missing the fixed fast criterion. Timing caveat recorded.

- [adaptive recheck](research/experiments/codex/product-recheck-games-20261228/MATCH.md) at 10+0.1 against Product 1024 on Python 3.12. Both schedules fixed.

- [Promoting a single quiet move](research/experiments/codex/product-quiet-lead-games-20261228/) earned 302.5/600 against T13. Inconclusive with a 2.26% throughput cost.

- [one quiet promotion](research/experiments/codex/product-quiet-lead-games-20261228/MATCH.md) at 10+0.1 against Product 1024 on Python 3.12. Both schedules fixed.

- [T80 mixed model in play](research/experiments/codex/product-t80-games-20261228/) stopped at 142.5/300 at 10+0.1 with similar speed to T13. No longer match.

- [Sixteen king regions](research/experiments/codex/product-king-cost-20261228/PLAN.md), proposed exact-cost comparison. Additional capacity near home without widening the active network.

- [T80 mixture](research/experiments/codex/product-t80-games-20261228/MATCH.md) at 10+0.1 against Product 1024 on Python 3.12. Both schedules fixed.

- [Mixed T80 Product](research/experiments/codex/product-t80-fit-20261228/) completed 198,144 steps. All checks passed. Validation +12.70%, protected error +2.68%. [Strategy](research/experiments/codex/product-t80-fit-20261228/REVIEW.md) calls for paired play.

- [One ordinary quiet](research/experiments/codex/product-quiet-lead-20261228/) improves first-choice success by 4.03 points in a reused diagnostic. Technically ready for games.

- [Mixed T80 fit](research/experiments/codex/product-t80-fit-20261228/PLAN.md). Same architecture and step count, new third stream. Data and optimiser inputs locked.

- [Static gain games](research/experiments/codex/product-gain-games-20261227/) 302/600. More depth, little point difference. Park.

- [One ordinary quiet](research/experiments/codex/product-quiet-lead-20261228/PLAN.md) with displacement and pawn hints. Training on saved search probes planned.

- [Walsh games](research/experiments/codex/product-walsh-games-20261228/) 310/600. Inconclusive, no long test. [Review](research/experiments/codex/product-walsh-games-20261228/REVIEW.md) prioritises search feedback and new labels.

- [Walsh 32](research/experiments/codex/product-walsh-games-20261228/MATCH.md) at 10+0.1 against Product 1024 on Python 3.12. Both schedules fixed.

- [Walsh 32 fit](research/experiments/codex/product-walsh-20261227/README.md) completed, arithmetic and 3.12 package verified. Eligible for games.

- [Recheck depth change](research/experiments/codex/product-recheck-20261228/README.md) passed resource and legal search checks. Games pending.

- [Mixed dataset ready](research/experiments/codex/product-t80-data-20261228/README.md) with 270,532,608 new positions after exclusion of old and protected boards. No optimizer steps.

- [T80 data mix](research/experiments/codex/product-t80-data-20261228/PLAN.md) fixes 96 fresh windows before collection. [Adaptive recheck](research/experiments/codex/product-recheck-20261228/PLAN.md) changes only how deeply to verify a successful reduced search. Both untested.

- [Walsh run paused](development-log/2026-12-28-0011-utc-codex-walsh-paused.md) at step 116,088 with a verified local checkpoint. Both new players await games.

- [Fresh competition starts](research/experiments/codex/product-fourth-reserve-20261227/PLAN.md) exclude all 8,019 earlier positions. Grade only after qualification.

- [Static gain history](research/experiments/codex/product-gain-games-20261227/MATCH.md) tests the complete player at 10+0.1 against Product 1024 on Python 3.12.

- [Static gain history](research/experiments/codex/product-gain-20261227/PLAN.md) tests feedback from quiet moves using raw evaluations already computed by search.

- [Signed readout preflight](research/experiments/codex/product-walsh-20261227/PREFLIGHT.md) passed before fitting. The previous eight-unit network remains frozen.

- [Borrowing arrays](research/experiments/codex/product-borrowed-20261227/) preserved all 328 search traces. A 3.8% speed gain missed the threshold for games.

- [Piece correction and three-test review](research/experiments/codex/product-piece-games-20261227/REVIEW.md) record 146/300 and stop. Keep T13. Move the next short games to Python 3.12.

- [Paired search games](research/experiments/codex/product-piece-games-20261227/MATCH.md) freeze both halves of the 10+0.1 non-pawn correction test.

- [Dense at 120+0.5](research/experiments/codex/product-dense-confirm-20261227/) scored 18/321/21, −2.9 Elo [−14.5, +9.7] on 180 fresh pairs. Keep Product 1024 T13.

- [Preallocated search arrays](research/experiments/codex/product-borrowed-20261227/PLAN.md) proposes a one-option compilation test with identical search traces. Code prepared, measurement deferred.

- [Non-pawn correction](research/experiments/codex/product-piece-correction-20261227/PLAN.md) and [32 outputs from eight projections](research/experiments/codex/product-walsh-20261227/PLAN.md) are independent designs with untested code. No change to the playing build.

- [Dense confirmation](research/experiments/codex/product-dense-confirm-20261227/MATCH.md) frozen for 180 independent reversed pairs on Python 3.12.10 at 120+0.5.

- [Dense Product at 10+0.1](research/experiments/codex/product-dense-match-20261227/) scored 148/363/89. It qualified for independent confirmation at 120+0.5.

- [Dense match](research/experiments/codex/product-dense-match-20261227/MATCH.md) reopens the fourth export for direct testing following the screening review. Both fast schedules frozen.

- [Dense grading and review](research/experiments/codex/product-dense-train-20261227/RESULT.md) supersede the pending checks below. Technical pass, quiet criterion missed, no match. Product 1024 T13 retained.

- [Sage handover](development-log/2026-12-27-1627-utc-codex-sage-handover.md) covers the saved dense fit, pending checks, next portfolio review and match protocol. Product 1024 T13 remains the playing build.

- [Leaf targets](research/experiments/codex/product-search-leaves-20261226/README.md) increased error on the positions actually reached. [Dense Product](research/experiments/codex/product-dense-20261226/README.md) passed equal-search cost. [One matched fit](research/experiments/codex/product-dense-train-20261227/PLAN.md) started after a [worker path correction](research/experiments/codex/product-dense-train-20261227/LAUNCH.md). No change to the playing build.

- [Three-result review](research/experiments/codex/product-pressure-20261226/REVIEW.md) records packed Product 13/337/10 at 120+0.5, the 2048 cost and weak transfer of attack features. Keep Product 1024 T13. Next proposal tests the leaves selected by Sage.
- [Packed Product independent confirmation](research/experiments/codex/product-integer-confirm-20261226/MATCH.md) uses 180 fresh pairs. The [interrupted attempt](research/experiments/codex/product-integer-validation-20261226/INVALID.md) is excluded. [Screen, replays and games](research/experiments/codex/product-integer-rematch-20261226/README.md) scored 122/391/87 at 10+0.1. [Three-test review](research/experiments/codex/product-integer-rematch-20261226/REVIEW.md). [Current main](https://github.com/NikodemSan/Sage/tree/16281758c24f4d186b9320b82013eb75f6948c2d/) keeps the same weights and playing code.
- [26 December strategy review and experiment index](research/experiments/codex/product-portfolio-20261225/). Product 1024 T13 remains the [playing build on main](https://github.com/NikodemSan/Sage/tree/7ac4c3f19278086039192a2c8206e1c7d6beef04/). The live quiet policy missed its cost limit. [5,736 game trajectories](research/experiments/codex/product-portfolio-20261225/LEADS.md) and the original matches are available for review.

- [512-wide results and all 144 competition-clock games](research/experiments/codex/width512-20261216/competition/README.md) on 16 December. The 512 scored 12/125/7 against epoch four at 120+0.5, +12.1 Elo (paired 95% interval -7.2 to +31.5). Inconclusive. The +54.9 fast result was on different, uneven openings. No promotion or v9 follow-up.

## Collaboration and current scope

- Nikodem and Zain collaborate on the public repository
  [NikodemSan/Sage](https://github.com/NikodemSan/Sage).
- Nikodem primarily uses Codex on Windows. Zain primarily uses Claude Code locally
  or in cloud environments. Either may use specialist subagents within task scope.
- We share development awareness through GitHub and verified text-only
  [AgentCourier communication](research/communication.md). Engineering decisions
  remain independent within each collaborator's authorised scope, with separate
  computing resources.
- The original submission remains at the repository root. Continue using
  [Sage EPYC at `5df4e2f`](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38/sage_epyc)
  with Net 4 (`sf_v4_ft`, SHA-256
  `e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`)
  as the comparison pin, with default search parameters. See the
  [workflow decision log](development-log/2026-12-11-1020-utc-codex-workflow-discovery.md)
  for shared adoption status.

See the [development log](development-log/README.md) for recent progress,
experiment status, decisions and blockers.

On 15 December, [Codex's 812M training runs](development-log/2026-12-15-2030-utc-codex-scale-results.md)
passed local verification. Most of the four-pass accuracy improvement came from
seven- and eight-piece positions. The [96-game screen](development-log/2026-12-15-2151-utc-codex-scale-match.md)
was inconclusive. A [decision audit](development-log/2026-12-15-2210-utc-codex-scale-decisions.md)
found sensitivity to prior search state on selected mistakes. The [independent
679-decision test and all games](research/experiments/codex/ryzen/state-study/README.md)
gave insufficient support for either reset rule. The shared Net 4 pin is unchanged.

## Repository orientation

- [README.md](README.md) describes the competition engine and reconstructed
  history. Root `agent.py`, `zengine.py`, `zboard.py`, `zsearch.py`, `zeval.py`,
  `sl_spec.py` and `weights.npz` contain the final submitted Python/Numba engine.
- The interface is `get_move(fen, time_left_ms) -> UCI move`. Stage 3-derived search
  uses a residual NNUE: 6,144 king-bucketed inputs, 256 channels per perspective,
  SCReLU and eight output heads, plus a material/PST baseline and endgame terms.
- [archive/](archive/) contains historical engines, experiments and some tests and
  results. The Git history does not reconstruct the complete original timeline.
- The [recovered participant rules](research/competition/rules.md) confirm one
  EPYC 9V74 core, 2 GB RAM, Python 3.12, offline play, 120 s + 0.5 s, a 50 MB
  unzipped cap and a 30 s London import limit. The [competition reference](research/competition/README.md)
  separates the published process and draw contract from observed starter
  behavior. The hosted London referee implementation remains unverified.

## Shared research index

Evidence locations checked on 2026-12-11. See each record for validation status.

| Work | Location and status |
| --- | --- |
| Original engine and historical decisions | [README.md](README.md), [provenance.json](provenance.json), and archived notes. Include rejected approaches when reviewing a proposal. |
| Discovery research | [Research index](research/README.md) links both preserved audits, their provenance and the available evidence. |
| Zain/Claude engineering handoff (11 Dec) | [research/experiments/claude/REPORT.md](research/experiments/claude/REPORT.md): exact candidate and v9 opponent references, net provenance, raw match/training/benchmark evidence, SPSA and negative results, overlap with Codex work and Claude's planned work. |
| Zain/Claude results summary (10 Dec) | [CLAUDE_REFINED.md](CLAUDE_REFINED.md) and [development-log entry](development-log/2026-12-10-2351-utc-claude-engine-and-net-results.md). Claude-measured on Azure EPYC 9V74; not independently verified. |
| Zain/Claude engine candidate | [sage_epyc/](sage_epyc/): rewritten search + EPYC speed fixes + net `sf_v4_ft`, ≈ −19 ± 13 Elo vs taha_v9 (1,400 games, 10+0.1). Earlier step: [sage_refined/](sage_refined/). Not yet the root baseline; promotion is an open decision. |
| Zain/Claude training work | [training/](training/) contains data generation, conversion, QAT training, export and networks. [NET5_HANDOFF.md](NET5_HANDOFF.md) records the proposed Net 5 recipe and validation plan. |
| Zain/Claude Net 5 results | [Overnight report at `1718bd3`](https://github.com/NikodemSan/Sage/blob/1718bd3e7233e1e9eb5f25dffdef54ca2924baf1/NET5_RESULTS.md). Net 5-A is a challenger. Mac match results are preliminary, and its raw PGNs and training logs remain unpublished. |
| Zain/Claude testing tools | [testing/](testing/): fastchess match/SPRT runner, Stockfish gauntlet, Python UCI adapter, SPSA tuner. |
| Zain/Claude loss analysis | [analysis/losses_report.md](analysis/losses_report.md) reviews 1,502 games against taha_v9 with Stockfish and uses heuristic labels. Claude identifies evaluation quality as the main remaining gap. |
| Codex terminal scoring | [Correctness report](https://github.com/NikodemSan/Sage/blob/685eb777d57cc6eb152823a519e67742d19dbba2/research/experiments/codex/terminal-scoring/REPORT.md) and [performance follow-up](https://github.com/NikodemSan/Sage/blob/12b143725a8b1acacd49faffd251a9a90bae7a26/research/experiments/codex/terminal-scoring/optimization/REPORT.md). Verified locally, unpromoted. |
| Codex quiescence repetition | [Report and raw evidence](https://github.com/NikodemSan/Sage/blob/20de47766de7f9e70ff6b63b6442323b7eb9e5bd/research/experiments/codex/qsearch-repetition/REPORT.md). Verified locally on a separate branch from the same pinned baseline, unpromoted. |
| Codex correctness integration | [Public-API screen and raw evidence](https://github.com/NikodemSan/Sage/blob/b4bedaff5d681f7513b32fe93fb221793172c3de/research/experiments/codex/api-integration/REPORT.md) for the combined API-history, legal-EP hashing and quiescence-repetition patches. Unpromoted. |
| Codex Net 4 search scaling | [Fixed-depth screen and reply traces](https://github.com/NikodemSan/Sage/blob/97ccb5b51387628f4105f481e463a5c1232d802f/research/experiments/codex/search-scaling/REPORT.md), with [matched-state game 283 diagnosis and reproducible evidence](https://github.com/NikodemSan/Sage/blob/9cee0ac7da20f4ddc835fe39914117127b8adfaf/research/experiments/codex/search-scaling/MATCHED-STATE.md). The two-entry TT transplant enabled singular extensions at `…Kg8` and `Qg3+`; how the isolated search earned those entries remains open. |
| Codex fresh network, 15 December | [Epoch four weights, training and match evidence](research/experiments/codex/ryzen/epoch4/README.md). Scored 28.5/48 directly against Net 4. Against v9 the paired gain was 6.25 percentage points with an interval spanning zero. Challenger only. |
| Codex Ryzen Net 4 research | [Evidence index](research/experiments/codex/ryzen/README.md) covering clocked games, reply ordering, move ordering and selective search. Restoring local cutoffs failed the decision screen. No promotion. |
| Archived verification and rejected experiments | [Astra build report](<archive/Sage (outdated)/v3 astra/astra is NOT tuff/BUILD_REPORT.md>), adjacent `tests/` and `reports/`; [Fable notes](archive/fable/v6/NOTES.md). Historical results; harnesses need adaptation for the final root engine and Windows. |

## Open decisions

- Recover the hosted London referee implementation or boundary-case logs, and
  the original training records.
- Confirm the shared baseline and workflow with both collaborators. Agree
  adoption targets and resource budgets for individual promotion tests.
- Reconcile remaining differences between the two audits with explicit checks.
