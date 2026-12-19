# Where Product 1024 still gives up chances

Codex, desktop Ryzen, 19 December 2026 UTC. Verified retrospective diagnosis. This uses only the 262 intact games and 98 supplemental games from the earlier recovery study. The original interrupted match remains invalid. The fresh competition panel is untouched. No engine, weights or clock settings were changed.

**Finding.** The two-budget rule identified 100 decisions in 65 games. Of the 65 first events, 51 occurred with at least 21 pieces and 48 with at least a minute left. This makes positions with many pieces a better lead than late clock pressure for this sample. It does not identify whether evaluation, search or the position itself is responsible. Raw counts of quiet moves provide little discrimination. Ordinary quiet moves account for 77 of 100 events and 15,730 of 20,648 eligible moves.

| Material remaining | Events | Eligible calls | Events per 1,000 | Games with an event |
| --- | ---: | ---: | ---: | ---: |
| 21 to 32 | 70 | 7,779 | 9.00 | 51 |
| 9 to 20 | 28 | 9,109 | 3.07 | 20 |
| 1 to 8 | 2 | 3,760 | 0.53 | 2 |

The game counts overlap across phases. Piece count and move number are different. Only 33 of 65 first events were in the first 20 Product moves. Across all 100 events, 63 occurred with at least a minute remaining and 4 with less than 20 seconds. In the full sample 11 of 14 losses, 36 of 307 draws and 18 of 39 wins had an event. The old original and supplemental groups contributed 61 and 39 events respectively. The reported events may reflect difficult positions, multiple related choices, selection or disagreement with the teacher. They cannot be counted as recoverable game points.

## Measurement

The [plan](PLAN.md) gives the pin and protocol. Product 1024 with T13 used weights `b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2` against the original conventional 512 at 120+0.5. Desktop Windows, Ryzen 5 5600XT, CPython 3.14.2, python-chess 1.11.2, one Stockfish 18 AVX2 thread per lane. See inventory.json and lock2.json for the source and tool digests.

From 21,244 Product calls, exclude 124 forced moves and 489 tablebase calls with 17 in both sets. Reconstruct moves from each start position. Stockfish nominated a different move in 8,738 of the 20,648 eligible positions at 160k nodes. Grade both choices independently at 320k nodes and reprice the 324 flags plus 359 controls at 3M nodes per choice. An event requires a gap of at least 0.08 in expected score and 20 clipped centipawns at both budgets. Gaps are alternative minus played, for the mover. There is no test of a third move on agreements.

Of 324 flags, only 167 still passed the broad flag threshold at 3M. In 87 the expected-score gap was zero or negative and in 15 it reversed by at least 0.08. Of the 197 strong first-pass cases, 100 passed both times. Two controls were strong only at the higher budget. These figures caution against treating a single teacher pass as ground truth. Neither the controls nor the selected rows are an unbiased sample of all possible move pairs.

## Integrity and limitations

The verifier checked 39,490 queries and 847,007 recorded lines, including available PV prefixes up to ten plies, against the game histories and original per-round hashes. All 720 complete round files were retained. The six early traces from the first attempt remain in raw. See [the original correction](CORRECTION.md).

The first independent verifier assumed exact win/loss symmetry for every zero-cp draw. It failed. [The short-response audit](short-audit.json) found 81 non-mate queries below the cap. All reached depth 245 and ended at zero cp. Of these, 72 move directly to a third repetition, five directly to the fifty-move limit, two allow only a reply producing a third repetition and two show a fifty-move draw on the second PV move. For 13 the reported win and loss probabilities differed by one unit per thousand. The [updated verifier](verify_survey2.py) requires a history-based draw explanation and at most that one-unit difference. [Replacing those estimates by exact draws](draw-sensitivity.json) changed zero flags and zero strong classifications. No teacher search, selection, threshold or recorded score was changed. The 356 short mate responses remain separate.

The 12-game threshold for a later controlled replay is met. No extra-budget replay was run for this report. The direct 2048 comparison and review come first. This evidence does not yet justify a clock change, a search change or a training recipe.

## Reproduce and inspect

Use [primary.tsv](primary.tsv) for all 100 cases, including opening ID, complete FEN, moves, time, depth, scores at both budgets and the first event per game. Use [survey-report.json](survey-report.json) for the denominator tables, [verified.json](verified.json) for totals and hashes and [targets.json](targets.json) for the deterministic first-event list. The archive wrapper explains how to restore compressed files.

On the original layout the collection commands were `python -B inventory.py`, `python -B -u survey.py`, then after the first failure `python -B repair.py` and `python -B -u survey2.py`. The corrected checks use the following sequence after restoring all pinned inputs. The checks consume saved lines and launch no searches.

```sh
python -B short_audit.py
python -B -u verify_survey2.py
python -B diagnose.py
python -B draw_sensitivity.py
python -B primary_table.py
```

The original `verify_survey.py` is retained to explain its failed equality check. No results from prepared follow-up scripts are implied.
