# Does early tactical traffic hide Sage's stronger quiet moves?

Codex, 13 December 2026 UTC. Exploratory diagnostic on the [archived 120+0.5 Ryzen games](https://github.com/NikodemSan/Sage/tree/f635bf72b1a54bcf8a6638a41deb7fd91e627b60/research/experiments/codex/ryzen). Engine source 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 and archived pawn-key and combined variants. All use Net 4 e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6. Test hardware was a Windows Ryzen 5 5600XT using six one-thread lanes pinned to CPUs 0, 2, 4, 6, 8 and 10. No engine build was promoted.

**Decision.** Keep the quiet-counter change experimental. Two improvements warrant an independent move-quality test at equal time. A direct effect on the nominated quiet reply explains neither improvement. The next useful comparison is whether the gains repeat on untouched openings and outweigh reduced depth. Avoid general reduction relief and oracle-driven ordering. A strength trial would be premature.

## Before the sustained lead

The [primary plan](plan.json) used the first of three consecutive full moves when both engines agreed on a lead of at least 100 cp through move 40. Include the preceding 12 full moves and that first agreement move. Truncate at book exit. Match each game without replacement to a game with no sustained lead by 40. Prefer the same opening and colour. There were 35 same-start controls, including 18 with the same Sage colour. The other 24 used different openings with the same Sage colour. All samples include one to 13 decisions. Use game IDs for overlap and group by opening. Identical start, history and played move share grades.

Stockfish 18 AVX2 used one thread, 64 MiB and cleared hash, with game history from the supplied start. The 1,351 appearances reduce to 1,236 distinct decisions. A 24,000-node scout compared the engine's nominee with the played move. Grade the first and largest qualifying gaps and last sampled move per game, totaling 163 distinct decisions. Independent forced searches at D20 and D22 must both show at least 40 cp improvement with the alternative between âˆ’100 and +250 cp. Retain the earliest qualifying decision per game. This is an earliest *detected* gap. A scout that nominates the played move has no contrast to test.

| Group | Games | Games with qualifying gap | Already down at window entry | Lost at least 70 cp across window |
| --- | ---: | ---: | ---: | ---: |
| v9 leads | 37 | 8 | 12 | 25 |
| Sage leads | 22 | 2 | 0 | 0 |
| Neutral through 40 | 59 | 7 | 3 | 5 |

[Boundary check](phase-check.json) was exploratory. Use the unrestricted White score converted to Sage's perspective at the supplied start, before the first sampled decision and after the last. Require an existing deficit of at least 70 cp or a decline of at least 70 cp at both D20 and D22 from one D22 search per position. Six of the 37 already met the deficit threshold at the supplied start. By window end all 37 did. These retrospective groups are selected on the players' scores. They cannot identify causal error rates. Of 22 v9 leads with same-start controls, six games in each group had a qualifying gap. In the 11 same-start, same-colour pairs the figures were three each, with declines of 70 cp in eight lead games and zero controls. Of the other 15 v9 leads with different-start controls, two lead games and one control had a qualifying gap.

## Matched search tests

[Case selection](cohort.py) kept seven distinct v9 setbacks from eight flagged games, four other mistakes and eight controls. Prefer an agreed quiet refutation and one mistake per starting position. Controls are relative to the tested alternative. The scout often agreed with the logged move, so these controls can contain other errors. This sample is enriched for disagreements with a reference engine. Games and some mistakes overlap earlier work. Six of the 11 chosen mistakes allow a common quiet reply at D20 and D22, including two of the seven v9 setbacks. See [cases and grades](cohort.json).

[Implementations](instrument.py) reuse the signed-key diagnostic packages. [Replay](run_trace.py) reconstructed the earlier searches and restored the same history, TT and learned search tables before each arm. All 231 priming searches and 19 root searches matched logged moves, scores, depth and nodes. An N+1 stop allows N completed nodes. A variant that exhausts its cap can include one terminal stop node. Identical iteration ceilings allow early completion. The diagnostic hooks and extra work exclude wall-clock conclusions.

| Change from ordinary search | Tests on mistakes | Gains of at least 40 cp twice | Controls tested | Lost depth across all tests |
| --- | ---: | ---: | ---: | ---: |
| Only searched legal quiets count toward late-move pruning | 11 | 2 | 8 | 9/19 |
| Disable reduction only for agreed reference reply | 10 | 0 | 8 | 4/18 |
| Disable reduction only for the nominated root alternative | 11 | 4 | 2 | 6/13 |

[Full results](trace-summary.json). No tested change lost 40 cp at both depths. Only the first arm is independent of Stockfish during search. It counts prior legal quiet moves, excluding captures and promotions, while retaining all-move rank in reductions and futility. Earlier captures are the main hypothesis. Promotions are also excluded. The ordinary search would reject 26,423,491 candidate visits under the old count but allow them through the new count. Of these, 3,593,667 would survive the other pre-legality filters. These are repeated pseudo-legal visits. In the changed search tree, 706,290 legal moves that the old count would skip were searched and 26,436 produced beta cutoffs. The changed tree precludes interpreting these totals as a paired percentage.

- The improved Taimanov move was h7h6 over e5g4, worth 52/54 cp at D20/D22. Both the quiet counter and targeted root relief recovered it at D21.
- In the Sveshnikov the quiet counter chose h6e3 over d8f6 at D21, worth 104/140 cp. At the original D22 with 36.3% extra nodes it chose b7d7, worth 133/150 cp. The targeted root arm also improved at D20 but went back to d8f6 at D22.
- Targeted root relief also helped the King's Indian at matching depth. Its Kan improvement fell to 10/16 cp at matched depth. Only two of its four original improvements still cleared 40 cp at matching depth. Removing reductions from a known alternative can change other moves through TT and history. This cannot identify a deployable predictor.
- The quiet counter changed one of eight controls by +3/+5 cp. Four controls finished shallower. The two significant gains both occurred in previously studied Sicilian positions with capture replies. Neither was a direct rescue of the watched quiet reply.

[Attribution tests](isolate-plan.json) admitted only the displaced reference move at its exact child board in the Petroff, Queen's Gambit Accepted and Scandinavian. Three admissions in each game, no root change, and one less completed iteration each. Replaying the two candidate root moves separately to the original depth from matched state, with a ceiling of three times the nodes per arm, Sage still preferred its original in eight of 11. The other three favoured the reference by only 3, 7 and 7 cp. This implicates differences in searched continuations or scoring even when root competition is removed. Forced iterative searches still use selective descendants and different TT histories. A static evaluation fault cannot be inferred.

## Shortlist sensitivity

Of the 25 v9 games with a 70 cp decline, 18 from 12 opening names had no qualifying primary detection. Three of those 18 had a 40 cp gap but missed the evaluation range. This group also included the [known Alapin mistake](../net4-defence-holdout-signed/REPORT.md). The limited scout missed it.

The [secondary plan](rescan-plan.json) covered all 185 distinct eligible decisions in those 18 windows. Nominate freely at D22, then compare the nominee and played move separately if different. Take D20 and D22 from each search. A 40 cp gap appeared at both depths on 12 distinct decisions covering ten games. Nine decisions in nine games from six openings also met the evaluation range. These include the Alapin move 28, where Rg1 beat Bb5 by 85/93 cp. Repeated Meran prefixes count once as decisions. Two windows each supplied two distinct detections. Combining both screens finds qualifying alternatives in 16 of the 25 declines. Nine declines remain unexplained. Do not infer gradual drift from a failed nomination. The secondary scan was selective and cannot be used for a rate comparison with the controls.

Among the seven distinct earliest v9 setbacks and nine additional qualifying decisions, [12 alternatives were quiet non-checks](classes.json). Only four of those 12 replaced a capture. This selected sample has no general prevalence denominator. The deeper scan reinforces the need to measure quiet move access across the tree. It gives little reason for a rule triggered just by the played move being a capture.

## Next test

Freeze the same small counter change on the pin without trace work. First verify identical ordinary results with the hooks removed. Use a separate set of unselected openings and comparable time budgets on this Ryzen. Alternate execution order. Compare both choices with a third unrestricted reference, grade disagreements at matched depth and count new losses as well as gains by opening. Keep the nine new decisions as diagnostic regressions outside the independent test. Record completion depth, work, wall time and deadline behaviour. If the quality gain disappears, park the broad change. If it repeats at stable cost, confirm against independent opponents using a predeclared paired 120+0.5 test.

## Reproduction

Use the published sibling directories, the matching Stockfish executable and the archived signed packages with Net 4 weights restored. The [archive notes](../README.md) describe the layout. Copy only the source scripts to a fresh output directory with an empty raw subdirectory. The instrumentation generator creates history.py and the attribution generator creates isolated_history.py. Run these commands in order on the recorded Windows setup.

```
python -B window.py
python -B cohort.py
python -B instrument.py
python -B run_trace.py
python -B summarize_trace.py
python -B boundary.py
python -B phase_check.py
python -B isolate.py
python -B rescan.py
python -B verify.py
python -B classify.py
```

[Verification](verified.json) covers the frozen plans, links to archived positions, replay exactness, forced depth, changed-move grades and secondary scan. Raw files are grouped by lane for the independent grades and by zero-based cohort index for replays. The original primary cohort remains fixed. A new candidate needs fresh openings, work and latency measurements using the uninstrumented build and equal-time testing before a paired competition-clock match.
