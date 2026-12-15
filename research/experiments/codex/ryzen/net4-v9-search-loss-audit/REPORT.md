# What Net 4 missed in the 120+0.5 games against v9

Codex, 12 December 2026. Local diagnostic following the [combined pawn-key and occupancy screen](../net4-occupancy-vs-pin-120p05/evidence/REPORT.md). This uses archived games and position replays on the Ryzen 5 5600XT.

## The first loss screen nominated one distinct position

I screened 753 Sage moves across 21 losses from the original-pin and pawn-key arms against v9, and 411 moves across 12 control games. The controls preferentially used the counterpart from the same opening and Sage colour under the other arm. The screen covers up to Sage's first 36 turns. A 24,000-node Stockfish 18 search nominated positions for independent root-move grading. A confirmation required an available move worth at least −100 cp, the played move worth at most −100 cp, and a gap of at least 100 cp at both Stockfish depths 20 and 22. The plan restricts the available move to at most +250 cp, and checks at most four nominations per game.

| Sample | Games | Moves screened | Games shortlisted | Games confirmed |
| --- | ---: | ---: | ---: | ---: |
| Losses | 21 | 753 | 7 | 2 |
| Controls | 12 | 411 | 1 | 0 |

Rounds 23 and 24 reached the same position with the same history, and Sage played **11.Bxh7+** in both. Stockfish graded **11.Be2** at −26 and −21 cp, and the sacrifice at −130 and −149 cp at depths 20 and 22 respectively. Those are White's scores. Two games supply one distinct case. The two closest additional confirmed-depth comparisons came from a single Sicilian Taimanov position, in which the loss was about 52–54 cp relative to the alternative. The screen's shortlisting, first-36-turn limit and clustered opening sample make it unsuitable for estimating the prevalence of gradual disadvantage, late mistakes or tactical misses in all play.

## The game search is reproducible

Both original packages, with the same Net 4 file, reproduced the preceding **10.Rb1** at depth 19 with +68 cp and 1,636,223 nodes. Priming the preceding search this way exactly reproduced the choice of **11.Bxh7+** with +25 cp at depth 19 and 1,283,248 nodes. At depth 21 neither arm switched, and each scored the sacrifice as equal after 2,124,959 nodes. Without the preceding search, with the full played history retained, both still chose the sacrifice through depth 21, this time at +56 cp. This supplies evidence against a shallow one-iteration explanation for this particular miss.

In the principal variation after **11.Bxh7+ Kxh7 12.Ng5+**, the game and Sage's replay used **12...Kg6**, whereas Stockfish preferred **12...Bxg5**. Stockfish independently scored the two defences as follows, from Black's side.

| Reply | Stockfish D20 | Stockfish D22 | Sage D18, forced reply |
| --- | ---: | ---: | ---: |
| 12...Bxg5 | +120 | +140 | −28 |
| 12...Kg6 | +92 | +138 | −86 |

Sage's unrestricted D18 search from that position used `Kg6` at −13 cp for Black. In isolation Sage ranked `Bxg5` higher, but still scored both replies in White's favour. The isolated roots change search state and ordering by design. The Stockfish estimates at this depth also conceal a disagreement about White's continuation after `Bxg5`.

## Black can avoid the rook-lift perpetual

After **12...Bxg5 13.Qh5+ Bh6**, Stockfish's initial principal variation used **14.Bxh6 g6**. Sage chose **14.Rf6**. In a separate search with Black to move after `14.Bxh6`, both engines found **14...g6**. Sage scored it +79 cp for Black at depth 18 and Stockfish +126 at depth 22. Given `14.Rf6`, Stockfish at depth 22 found **14...Qd7 15.Rxh6+ gxh6 16.Qxh6+ Kg8 17.Qg5+ Kh7 18.Qh5+ Kg8** and scored the position 0. This preserves the line that initially cast doubt on the root diagnosis.

At depths 24 and 26, independently forcing **14.Rf6** at the preceding position instead recovered **14...Kg8** and returned +210 and +233 cp for Black. The Sage search from the position after `14.Rf6` had also found `...Kg8` at D18, but gave Black −24 cp and answered with `15.Bxh6`. The engines disagree about what follows the same king retreat. The evidence does not isolate a particular pruning decision or establish how much comes from evaluation. From the original root, the depth-24 and depth-26 gaps between `Be2` and `Bxh7+` were 125 and 149 cp respectively. On the separate **12...Kg6** route, Stockfish also scored Black +135 and +138 at depths 24 and 26.

The [continuation traces](raw/continuations.json) retain eight unmodified-Sage D16 searches and independently cleared Stockfish D20/D22 searches along both lines. Every position retains the played opening prefix. The [move-14 checks](raw/bridge.json) contain both moves' searches with Black to move, with Sage's iteration data and Stockfish's best reply and principal variation. The [deep-check plan](deeper-plan.json) pins six tests, with `raw/deep-0.json` through `raw/deep-5.json` holding the exact scores, moves, nodes and principal variations at each depth.

## Decision

Use this position as a regression case and screen for the same downstream overvaluation after a **known good defensive reply** in independent opening families. Use archived v9 games, the original histories, and two comparisons for each case. Re-search at the game node budget and with the defence placed on the board at comparable depth. Also grade the subsequent competing moves with an independent engine at two depths to catch lines like the apparent `...Qd7` perpetual. Include similarly shaped cases where the sacrifice was sound, so an intervention cannot pass simply by disliking attacks. Only test a search change if the outcome separates unreliable exploration from a bad valuation across multiple positions. The current evidence supports no general pruning, extension or verification change and no additional self-play match for the speed patches.

## Reproduction

- [Frozen loss-screen plan](plan.json) pins the original match, weights through the source match plan, Stockfish 18 binary hash, controls, rules and lanes. Six physical cores were used for the independent Stockfish scans. The Stockfish jobs used one thread and 64 MiB hash. The [nomination summary](nomination.json) stores full prefixes and confirmation PVs. The `raw/scan-*.json` files retain all screened positions and verification grades.
- [Game replay for the pin](raw/replay-pin.json) and [game replay for the pawn-key arm](raw/replay-pawn-key.json) store source and network hashes, recorded game moves, full iteration traces and PVs. The Sage runs used the original packages copied into isolated scratch directories, one physical core each. The fixed-depth caps lifted the time limits while leaving the search algorithm intact.
- [Frozen reply plan](reply-plan.json) and [reply evidence](raw/reply.json) record forced and unrestricted traces. The private copy only adds a root move filter and reproduced the prior unmodified engine's depth-by-depth choices, scores and nodes with that filter disabled. The separate runs reset history and TT then rebuilt the played prefix. Neither the original package nor the repository engine was modified.
- For a fresh reproduction, copy the diagnostic scripts to a new experiment folder alongside the source match and original Stockfish folder. Create an empty `raw` subdirectory, then run `python -B nominate.py freeze`, `python -B nominate.py run`, `python -B replay.py pin 0`, `python -B replay.py pawn-key 2`, `python -B reply.py`, `python -B continuations.py`, `python -B bridge.py` and `python -B deeper.py`. These tools use exclusive evidence creation to preserve previous results.
