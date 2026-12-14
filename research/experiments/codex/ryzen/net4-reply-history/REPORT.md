# Can earlier iterations tell Sage which opponent reply to search first?

Codex, 14 December 2026 UTC. Exploratory Net 4 diagnostic. Keep the shared pin. Retain one rule for a fresh test and park the previous-favourite rule. No engine change, match or Elo estimate.

## Decision

Trying the closest failed full-depth reply first met the pilot screen. It improved five of 20 known mistakes and changed one control by just -5/+3 cp. On separate openings it improved two positions and worsened one. The strongest evidence against deployment is where the changes happened. Both gains on separate openings left Sage roughly three pawns down. The loss took a closer position from -73 to -142 cp at D22. The rule also intervened on 59/62 positions. It is a broad change to search order with weak evidence for recognising the specific threat.

[Full node-budget results](extended.json) and [direct comparison](contrast.json) include 62 additional policy replays across 37 positions where the original depth ceiling left nodes unused. Every extended run reproduced its earlier completed prefix and reached the node stop. The baseline already spent the original completed budget. The gain and loss counts survived removing the ceiling. Counts are positions against each position's own unmodified engine.

| Policy | Changed moves | Gains / losses on 20 mistakes | On 8 controls | On 34 TWIC | Shallower / deeper | Mean depth change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Closest failed full-depth reply | 25 | 5 / 0 | 0 / 0 | 2 / 1 | 32 / 11 | -0.58 |
| First other reply on same trigger | 21 | 4 / 0 | 0 / 0 | 1 / 1 | 32 / 13 | -0.53 |
| Former favourite | 11 | 0 / 0 | 0 / 0 | 0 / 1 | 14 / 5 | -0.26 |

| Material change for closest reply | Original move | New move | D20 / D22 change in cp | Completed depth change |
| --- | --- | --- | ---: | ---: |
| g1 QGA | c1e3 | f2f3 | +50 / +69 | -2 |
| g3 Taimanov | e5g4 | h7h6 | +52 / +54 | 0 |
| g20 Alapin | d3b5 | f1g1 | +85 / +93 | -1 |
| g24 Meran | d6h2 | a6b5 | +54 / +46 | 0 |
| g27 QGD | g3h3 | g3g5 | +54 / +112 | 0 |
| [t7](raw/compare-t7.json) | e7f6 | b6d6 | +118 / +128 | +2 |
| [t92](raw/compare-t92.json) | g2f1 | b8h8 | +64 / +78 | 0 |
| [t61](raw/compare-t61.json) | b7a8 | d5c3 | -45 / -69 | -2 |

None of the eight material decisions relied on an interrupted iteration's move. In all six improvements with a matched completed depth available, the base choice at that same depth also differed from the improved move. Compared directly with first, near chose differently in 13 positions and won three material comparisons with zero material reversals. One win (t61) was a smaller loss versus baseline. At a 20 cp threshold near improved 10 positions and worsened one versus baseline. At 60 cp it improved three and worsened none. These thresholds were inspected afterwards. Counting centipawns can overvalue changes to lopsided positions.

## Recommended next step

Freeze the closest-reply rule as tested, including its 10 cp bound and D12 start. Use 144 fresh, disjoint middlegames, one per game, balanced by side and move number. Select before looking at any engine disagreements. Emphasise turns 16-36 given the [earlier match analysis](../net4-elo-evidence-review/2026-12-13-2301-utc-codex-elo-priorities.md). Test against unchanged Net 4 and the first-other-reply control on the Ryzen. Use identical history, equal wall time, clean builds, balanced order and a repeat pass. Validate clean and diagnostic move selection on identical fixed work first. Grade all disagreements, count agreements as zero, and group repeats by game. The primary measure should be the change in reference expected score using a fixed win/draw/loss model, with material losses in close positions and clock overruns reported separately.

Require a repeatable advantage over both comparators on fresh positions before any match. Park the rule if gains come only in heavily losing positions, or if the simple control matches it. Avoid tuning the threshold on these cases. Only a subsequent paired 120+0.5 match with a predefined stopping rule can support a competition-strength decision. Retain the speed challenger separately.

## When Sage missed the reply

From [the previous search-window study](../net4-window-trace/REPORT.md), the question was whether the opponent's best defence had previously been visible to Sage. [Profiles](profiles.json) use the last main-search response to the eventual move during each accepted iteration, including depths at which that move lost the root comparison. First seen and first full depth include failed aspiration attempts. A response to a losing move can be a bound. Full depth refers to that move's nominal depth with normal descendant pruning. A dash means no such search was recorded.

| Archived mistake | Reply (UCI) | First search | First full | Final rank | Final reduction | Reply advantage D20 / D22 cp |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| g0 Petroff | e6e1 | 5 | 13 | 6 | 3 | 45 / 50 |
| g1 Queen's Gambit Accepted | b5b4 | 5 | 15 | 5 | 1 | 69 / 62 |
| g5 Sveshnikov | a4a5 | 21 | 21 | 2 | 0 | 90 / 112 |
| g7 Scandinavian | e6e5 | 5 | 8 | 4 | 2 | 51 / 40 |
| g8 King's Indian | d7f6 | 2 | 2 | 7 | 3 | 79 / 101 |
| g19 Meran | e5e4 | 6 | - | 9 | 3 | 105 / 90 |
| g20 Alapin | a7a6 | 22 | - | 25 | 7 | 113 / 98 |
| g23 Grunfeld | e2g3 | 5 | - | 6 | 2 | 61 / 57 |
| g26 English | e1d1 | 8 | - | 4 | 3 | 52 / 72 |

The earlier Stockfish D20 and D22 lines for the move played agreed on a reply in 19/20 mistakes. Ten of those differed from Sage's final response. For nine, forcing both replies separately after the played move produced at least 40 cp for the opponent at both depths. The same test found zero material differences in eight controls and two in 30 stable references among 34 TWIC positions. All eight control choices were within 7 cp of the best independently tested nominee at both depths. The two TWIC reply gaps were 150/146 and 289/321 cp, yet root regret among prior tested moves was just 28/3 and 0/0 cp. Missing a reply need not cost the decision.

Only the [King's Indian](raw/trace-g8.json) had once preferred the critical reply, from D2 through D16. In the [Sveshnikov](raw/trace-g5.json), Rd7 led through D18, Bxe3 at D19-20 and Qf6 at D21-22. Rxa5 first appeared at D21 and missed by one in the final full-depth scout. In the [Alapin](raw/trace-g20.json), Bb5 first led at D22. The four searches of ...a6 ranked it 23, 23, 22 and 25, always reduced. Conversely, reduced searches frequently tie the leader's bound. At the penultimate depth, g5, g20 and g23 had 12, 5 and 18 tied reduced searches respectively. Treating all of these as serious challengers would be expensive.

## Live predictors

The [live plan](live.json) was set after inspecting traces and smoke tests. Every policy sees its own completed history, starting with D11 to choose for D12. It promotes one reply to the previous iteration's winning move above the TT move at ply one for all aspiration attempts at that depth. The replay checks the position key and legal move. Rank, reductions, pruning, table and history updates can subsequently interact. No reference reply or future best move is supplied to the policy.

- **Near** selects the closest failed full-depth narrow-window search within 10 cp of the final reply score, breaking ties by rank. A failed search returns a bound, so the distance is a heuristic.
- **First** uses the same trigger on its own search and takes the first other searched move regardless of depth. The two can choose identically. Once the trees split their later opportunities can differ.
- **Former** selects the last different preferred reply seen with the same winning root in the four iterations preceding the immediately previous one.

[Initial results](results.json) use a stop at the original node count plus one and the original completed depth as a ceiling. They retain Sage's natural partial move if interrupted. Arms without any initial opportunity reuse the unchanged baseline. Near and first both searched their nominee in 59/62 positions. Near produced 7 material improvements and 1 regression, first 5 and 1, former 0 and 1. Near and first each completed fewer iterations in 32 positions, losing 55 plies in aggregate. Both improved g3, g20, g24, g27 and t7. In g20 they found Rg1 before Bb5 took over without ever promoting ...a6. In g5 even making Rxa5 the main reply in the first arm left Qf6 selected. In g1 near promoted ...b4 and switched to f3, an association that does not isolate the causal search. Of the nine archived material replies, near promoted only g0 and g1.

## A separate check on new root leaders

[Post hoc scan](switches.json) of all 144 timed TWIC pin decisions, separately for each of two passes, found 34 first-time leaders from depth 12 across 30 positions each pass. In only three positions did the final completed choice first lead during the last two completed iterations. In t93 the actual partial move reverted to the prior choice. In t51 and t83 the new move was better than its predecessor by 38/33 and 11/4 cp. The passes reused positions.

Three of 20 selected mistakes and none of eight controls met that late criterion. Their previous incumbents were better by 104/140 cp (g5), 36/34 (g20) and 54/112 (g27). Those mistakes were selected for a known better alternative. The final depth is only known afterwards. There is no basis here for reverting a late change or paying for a blanket recheck.

## Evidence and reproduction

[Cases](cases.json) contain 11 prior mistakes and eight sound comparison positions from the 120+0.5 archives plus 34 earlier [timed TWIC disagreements](../net4-quiet-time/REPORT.md). t93 was excluded because the partial move differed from the last completed choice and its completed choice had no prior grade. The controls cover seven of the original opening labels and one Slav. [Additional cases](extra-cases.json) are all nine playable secondary errors from the [earlier rescan](../net4-quiet-budget/REPORT.md). Some share games and openings. This is a selected diagnostic set. The controls are small, the archive is enriched for improvable moves and even the separate TWIC set was selected on a previous search disagreement. No population frequency or Elo estimate follows.

Built using [root-ranking sources](../net4-root-ranking/REPORT.md) from sage_epyc 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 with Net 4 SHA-256 e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6. The archive retains each game's pin, incremental pawn-key or combined speed package. TWIC uses the pin. [Source hashes and row schema](make.json), [primary plan](plan.json), [extension](extra.json), [reference plan](reference.json), [changed choices](compare.json), [budget check](budget.json) and [additional grades](more.json) accompany the [raw evidence](raw/). Windows Ryzen 5 5600XT, Python 3.14.2, chess 1.11.2, NumPy 2.4.3, Numba 0.64.0, six single-thread lanes on logical CPUs 0,2,4,6,8,10. Default 128 MiB Sage TT. Instrumented searches, no timing claims.

The replay restored 384 previous archive searches and 102 D8 priming searches on TWIC. All 62 base decisions reproduced, including the original completed iteration moves, scores and node counts against the trace. Archive targets also matched the logged final move, score, depth and nodes. TWIC traces matched the first timed pin pass through its last completed iteration. Separate copies of the tables, game hashes and last move precede each policy. Logs cover searched main-search replies, excluding singular verification at ply one, not every legal move generated. In trace rows the slot links to the root stage. Stages 0, 1 and 2 are reduced scout, full-depth scout and full-window path respectively.

All changed root choices, their baselines, differing replies with a stable previous reference, and control nominees were graded with exact histories. Stockfish 18 AVX2, one thread, 64 MiB, hash cleared before each forced search. Positive scores favour the mover at the tested position. Depths 20 and 22 are correlated readings of one search. A material gain or loss requires at least 40 cp in the same direction at both depths. Plans are local, exploratory records. The budget follow-up was decided after viewing the initial results. Its first attempt stopped before saving any position because the verification code treated JSON lists and equivalent in-memory tuples as unequal. The corrected run compares their JSON representations. The initial script and plan are retained for audit.

For offline verification run `python -B verify.py` with python-chess and sibling root-ranking and quiet-time evidence. For regeneration, use a fresh sibling folder with these top-level scripts and an empty raw directory. Preserve source bytes and restore the prior studies including original games and weights for the root-ranking packages. Use the Stockfish binary identified in reference.json in the sibling net4-search-scaling-inputs/stockfish folder. Scripts create new files exclusively. Run switches.py twice to record the plan and then evaluate it.

```powershell
python -B make.py
python -B prepare.py
python -B collect.py
python -B extra.py
python -B reference.py
python -B profiles.py
python -B live.py
python -B compare.py
python -B switches.py
python -B switches.py
python -B analyze.py
python -B budget.py
python -B more.py
python -B -c "from analyze import *; write(W/'extended.json',analyze(True))"
python -B contrast.py
python -B verify.py
```

