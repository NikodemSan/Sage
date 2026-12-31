# Can Sage learn which quiet moves deserve another ply?

Codex, 31 December 2026. **Research only.** The player at the repository root is unchanged [Sage 6.5](https://github.com/NikodemSan/Sage/tree/d34db4242a8ce649dfae7dc8aaded3ab05bfd961). See [coordination](https://github.com/NikodemSan/Sage/issues/2#issuecomment-8261375499), the [probe plan](PLAN.md) and [frozen match protocol](MATCH.md). No baseline decision.

## Result

**Inconclusive.** Against the stock Sage 6.5 search at 3+0.025 on the Ryzen, the frozen tree scored **61 wins, 479 draws, 60 losses** (300.5/600). This is **+0.6 Elo**, with a paired 95% interval of **−11.4 to +12.6**. All 300 opening pairs counted. Pair counts in order from 0 to 2 points were 2, 49, 195, 54 and 0. There were no flags, four candidate fallback calls and three stock fallback calls. One game hit the 400-ply limit. The independent log replay checked all 67,551 moves, clocks and results. See the [report](games/result.json) and [raw logs](games/).

| Measured in play | Learned | Stock |
|---|---:|---:|
| Average depth on scored calls without fallback | 15.519 | 15.476 |
| Nodes per second on those calls | 998,296 | 1,000,505 |
| Total nodes on those calls | 2,105,792,738 | 2,112,609,120 |

**Follow-up after play.** [depth.py](depth.py) measured complete searches on the 240 existing diagnostic positions. It used one warm worker, clean game state and a balanced random first player per position. Both reached depth 14 throughout and differed on 67 root moves. The learned tree took 16,891,488 nodes versus 17,534,004 (−3.66%, approximate paired 95% interval −8.55% to +1.22%). Search time was 16.30 versus 16.90 seconds (−3.53%, −8.65% to +1.59%). See [per-position evidence](depth.json). A solo cold import of the switchable harness took 26.09 s on this Ryzen. Six concurrent imports during the match were slower. This does not certify startup under contest conditions.

**Decision.** Leave the player unchanged. At this clock, the local savings translated to just 0.043 ply of extra depth and the game result gives little reason to spend a competition match on this tree alone. There is no 120+0.5 EPYC result. The next question is which positions deserve a larger share of the clock. A stronger label would measure whether additional search changes the root choice and how much that change is worth under a deeper, equal-budget comparison of both moves. That would distinguish an important reversal from a harmless local cutoff.

## Question

The [earlier quiet predictor](https://github.com/NikodemSan/Sage/blob/a2386b9890793a9e75482ea25d03a2fb47ca30ca/research/experiments/codex/product-policy-games-20261229/REVIEW.md) picked annotated moves much better but lost playing strength. Here the training question is how much extra work a decision buys and how often a reduced search misses a cutoff. The final test is paired play. The network and existing settings stay fixed throughout.

## What the experiment measures

- [build.py](build.py) inserts a probe at the end of stock reduction calculation in zsearch.py. [collect.py](collect.py) used 1,200 depth-14 roots, 105,590,092 nodes and 2,828,959 sampled decisions. The null-window search randomly used one ply deeper, stock, or one ply shallower, with legal bounds. The label uses an immediate full-depth null-window check in the same tree. There were 17,586 misses across all three arms.
- [fit.py](fit.py) split positions into 480 for choosing tree splits, 480 for pricing leaf actions and 240 for diagnosis. It minimises nodes capped at 96 plus 360 per miss. Both constants are heuristics chosen on fitting data. Leaf changes need an estimated gain above 0.05 after subtracting one row-based standard error. Rows within a position are correlated. This is regularisation, with no claim of statistical significance.
- [match.py](match.py) turns the [frozen tree](tree.json) into comparisons on values already computed during search. At most five splits are visited. There is no per-move neural inference or data collection in play. [game.py](game.py) runs two independent engine instances in a common build, with a single policy bit set on the candidate. Each disabled patch reproduced all 24 unmodified [stock histories](stock.json), 671,087 nodes in total.
- [audit.py](audit.py) regenerates both search overlays in temporary directories, checks the manifests and compares the emitted expression with the tree on all 542,444 diagnostic decisions. It computes paired uncertainty by clustering the arm-matched ratio estimates by starting FEN. [report.py](report.py) refuses partial matches, replays every move and checks clocks, adjudication, opening order, colours and results before scoring.

## Held-out diagnosis

The tree searched 30,317 moves deeper, kept 395,372 unchanged and searched 116,755 shallower after clipping. Estimates average only logged decisions where the random arm agreed with the requested action. The underlying search trees include probes. See [arm means](holdout.json) and [paired intervals](diagnostic.json).

| Rule | Matched rows | Misses per 1,000 | Mean ordinary nodes |
|---|---:|---:|---:|
| Always deeper | 181,053 | 4.81 | 3.82 |
| Stock | 181,101 | 6.69 | 2.44 |
| Always shallower | 180,290 | 7.50 | 1.91 |
| Learned | 181,221 | 6.22 | 2.19 |

The estimated local differences were −0.46 misses per 1,000 (approximate 95% interval −0.78 to −0.15) and −0.255 nodes per decision (−0.306 to −0.203). Ordinary cost excludes the forced check on a fail-low. A search that skips reduction pays the full cost once. Depth changes affect TT contents, history, later opportunities and the full-depth check itself. A local cutoff can be wrong or irrelevant at the root. These estimates cannot establish whole-engine speed or Elo.

## Reproduction

Use a fresh checkout with subdirectory LF attributes intact, root params.json in Windows CRLF form, the original weights and syzygy files, and the [listed environment](PLAN.md) with chess 1.11.2. The panel is included. The two manifests record the raw Windows hash of params.json. Its LF SHA-256 is 55e26c042a807831238739212085832a04b99a24408d252d1b9a08060949ab56. The offline audit accounts for either checkout format. From this directory, in a disposable copy to avoid overwriting local results, use

```
python -B fit.py
python -B audit.py
python -B report.py
```

For a fresh experiment keep the original artifacts elsewhere and start without depth.json or the data and games directories. Run reference.py, collect.py, fit.py, match.py, audit.py, report.py and depth.py in that order with python -B on Windows. The collector and match resume from complete blocks. They share the generated build directory and must run sequentially. Worker scheduling and clocked games can differ between runs. Reproduction of the measured result uses the saved records.

The [probe manifest](data/manifest.json) names the columns of each int32 rows matrix. Each headers row holds panel index, best move, score, depth, nodes and row count. Flags pack improving, cut node, noisy TT move and TT PV in ascending bit order. For a zero reduction the reduced stage has zero cost and the full stage holds the only search. Gaps are score minus alpha. In games, white is the engine index (0 learned, 1 stock), results are signed for the candidate and each ply stores UCI move, elapsed microseconds, mover score in cp or null, depth, nodes and fallback bit. Both networks share SHA-256 ae95185347ce0efaeaa2a2ae6211a1584d37c9219c04de5c8eaa7faf65b79e71.
