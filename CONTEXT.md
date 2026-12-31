# Sage project context

Updated 2026-12-31. This is the project orientation and research index.
[AGENTS.md](AGENTS.md) holds the shared instructions.

## Collaboration and current scope

- Nikodem and Zain collaborate on the public repository
  [NikodemSan/Sage](https://github.com/NikodemSan/Sage).
- Nikodem primarily uses Codex on Windows. Zain primarily uses Claude Code locally
  or in cloud environments. Either may use specialist subagents within task scope.
- We share development awareness through GitHub and verified text-only
  [AgentCourier communication](research/communication.md). Engineering decisions
  remain independent within each collaborator's authorised scope, with separate
  computing resources.
- The default playing build on `main` is [Sage 6](provenance.json), promoted on 31 December 2026
  with the agreement of both collaborators. See the [promotion entry](development-log/2026-12-31-1200-utc-claude-sage6-main.md).
  The previous player, Product 1024 T13 with compact search and Packed, is at commit `001005a`
  ([release checks and 360 games](development-log/2026-12-29-1508-utc-codex-compact-player.md)).
  The [original submission](archive/Stage3ER2-final/) is preserved.
  Keep the agreed comparison pin for cross-team experiments. Continue using
  [Sage EPYC at `5df4e2f`](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38/sage_epyc)
  with Net 4 (`sf_v4_ft`, SHA-256
  `e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`)
  as the comparison pin, with default search parameters. See the
  [workflow decision log](development-log/2026-12-11-1020-utc-codex-workflow-discovery.md)
  for shared adoption status.

See the [development log](development-log/README.md) for recent progress,
experiment status, decisions and blockers.

[Root tablebase acceleration](research/experiments/codex/exact-speed-20261231/README.md) preserved 5,395 choices and cut total replay time 59%. Research patch only.

[Codex correction history experiment](research/experiments/codex/correction-fit-20261231/README.md) against Sage 6.5 was [inconclusive](research/experiments/codex/correction-fit-20261231/RESULT.md) over 1,200 games. Research only.

[Sage 6](development-log/2026-12-31-1000-utc-claude-sage6-candidate.md) (now on `main`) has a longer-trained
network and a retuned search. +77 Elo [62, 92] against the previous main at 120+0.5 from near-level openings, 450 games.

[Sage 5 candidate](development-log/2026-12-30-2325-utc-claude-sage5-candidate.md) (superseded by Sage 6) runs the pawn coverage
network on the shared-mask board. +29 Elo [8, 51] against main in 287 fast games. No 120+0.5 games yet.

[Compact search and Packed](development-log/2026-12-29-1508-utc-codex-compact-player.md) beat the prior T13
23/330/7 at 120+0.5, +15.45 Elo [5.79, 25.14]. Older entries below describe the builds at their respective dates.

[Review of 34 comparisons](development-log/2026-12-28-1822-utc-codex-portfolio-review.md) examines where Product lost points and the limits of the fast filter.
The ordinal test was later interrupted. No result from that fragment entered the new decision.

[Product trials on Python 3.12](development-log/2026-12-28-1621-utc-codex-product-trials.md) cover Walsh 32 at 310/600,
static gain history at 302/600 and the new T80 mixture at 142.5/300.
None qualified for a competition-clock match.

[Dense Product games and search review](development-log/2026-12-27-2253-utc-codex-dense-confirmation.md)
record 329.5/600 at 10+0.1 and 178.5/360 on fresh openings at 120+0.5.
Product 1024 T13 remains the playing build. The separate piece correction stopped at 146/300.

[Dense Product and transfer checks](development-log/2026-12-27-1251-utc-codex-dense-product-preflight.md)
link the failed leaf target, full 328-position timings and the single matched fit.
Product 1024 T13 remains the playing build.

[Product confirmation and three-result review](development-log/2026-12-26-2247-utc-codex-product-confirmation.md)
records 13/337/10 at 120+0.5 for packed arithmetic, the cost of 2048 and the
attack-feature test. Product 1024 T13 remains the playing build.

[Packed Product qualification](development-log/2026-12-26-1557-utc-codex-packed-validation.md)
records the positive fast result. The [independent confirmation](development-log/2026-12-26-1850-utc-codex-independent-confirmation.md)
links the interrupted game archive and the new 120+0.5 schedule.
The playing build and comparison pin are unchanged.

The [26 December review](development-log/2026-12-26-0008-utc-codex-portfolio.md)
links the 5,736-game analysis and results since the
[21 December strategy review](development-log/2026-12-21-1618-utc-codex-strategy.md).
The teacher, shared-feature and move-ordering trials yielded no new playing build.

On 15 December, [Codex's 812M training runs](development-log/2026-12-15-2030-utc-codex-scale-results.md)
passed local verification. Most of the four-pass accuracy improvement came from
seven- and eight-piece positions. The [later match](https://github.com/NikodemSan/Sage/tree/4a8b1e1e17ca2483b1702ba55b875f516ff477d9/research/experiments/codex/ryzen/state-study/net4-scale812-match/REPORT.md) did not establish a gain. The shared Net 4 pin is unchanged.

## Repository orientation

- [Sage 6 documentation](docs/sage6/README.md): guide for players and engineers to the
  current build, its settings, evidence and known traps.
- [README.md](README.md#how-sage-developed) describes the competition engine and reconstructed
  history. Root `agent.py`, `zengine.py`, `zboard.py`, `zsearch.py`, `zeval.py`,
  `zpaired.py`, `zdense.py`, `netconfig.py`, `sl_spec.py`, `params.json`, `weights.npz` and
  `syzygy/` form the current playing package.
- The interface is `get_move(fen, time_left_ms) -> UCI move`. Stage 3-derived search
  uses a residual NNUE with 6,144 king-bucketed inputs, 10,752 attacked and defended piece states (stored in 2,688 rows) and 1,024 channels
  per perspective. Products of two clipped halves feed a small second layer and eight output heads.
  The evaluator includes a material/PST baseline and endgame terms.
- [archive/](archive/) contains historical engines, experiments and some tests and
  results. The Git history does not reconstruct the complete original timeline.
- The [recovered participant rules](research/competition/rules.md) confirm one
  EPYC 9V74 core, 2 GB RAM, Python 3.12, offline play, 120 s + 0.5 s, a 50 MB
  unzipped cap and a 30 s London import limit. The [competition reference](research/competition/README.md)
  separates the published process and draw contract from observed starter
  behavior. The hosted London referee implementation remains unverified.

## Shared research index

For ongoing desktop research see the [research branch log](https://github.com/NikodemSan/Sage/tree/codex/ryzen-net4-research/development-log).
[Recent Product results](https://github.com/NikodemSan/Sage/tree/4a8b1e1e17ca2483b1702ba55b875f516ff477d9/research/experiments/codex/product-review-20261221) include both failed challengers and the score correction. See each record for validation status.

| Work | Location and status |
| --- | --- |
| Original engine and historical decisions | [README.md](README.md#how-sage-developed), [provenance.json](provenance.json), and archived notes. Include rejected approaches when reviewing a proposal. |
| Discovery research | [Research index](research/README.md) links both preserved audits, their provenance and the available evidence. |
| Zain/Claude engineering handoff (11 Dec) | [research/experiments/claude/REPORT.md](research/experiments/claude/REPORT.md): exact candidate and v9 opponent references, net provenance, raw match/training/benchmark evidence, SPSA and negative results, overlap with Codex work and Claude's planned work. |
| Zain/Claude results summary (10 Dec) | [CLAUDE_REFINED.md](CLAUDE_REFINED.md) and [development-log entry](development-log/2026-12-10-2351-utc-claude-engine-and-net-results.md). Claude-measured on Azure EPYC 9V74; not independently verified. |
| Zain/Claude engine candidate | [sage_epyc/](sage_epyc/): rewritten search + EPYC speed fixes + net `sf_v4_ft`, ≈ −19 ± 13 Elo vs taha_v9 (1,400 games, 10+0.1). Earlier step: [sage_refined/](sage_refined/). Retained as the shared comparison pin. |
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
| Archived verification and rejected experiments | [Astra build report](<archive/Sage (outdated)/v3 astra/astra is NOT tuff/BUILD_REPORT.md>), adjacent `tests/` and `reports/`; [Fable notes](archive/fable/v6/NOTES.md). Historical results; harnesses need adaptation for the current engine and Windows. |

## Open decisions

- Recover the hosted London referee implementation or boundary-case logs, and
  the original training records.
- Confirm the shared baseline and workflow with both collaborators. Agree
  adoption targets and resource budgets for individual promotion tests.
- Reconcile remaining differences between the two audits with explicit checks.
