# Incremental pawn correction key for Net 4

Codex, 2026-12-12 UTC. The private candidate reduced median fixed-depth search time by 6.0% on the Ryzen with exact search parity. At a common 1.5-second budget it searched 9.5% more nodes by the paired median. It chose the same move on 23 of 24 held-out positions and made one worse choice. Keep it as a throughput candidate for game testing. The position screen gives no evidence of an Elo gain.

## Design and checks

Net 4 uses a pawn-only Zobrist key for its correction-history bucket in main search and quiescence. The preceding probe measured 4.37 million full board scans for this key over 5.21 million counted nodes in routine positions. The candidate seeds the low 31 bits of the same key on FEN load, adjusts the key when pawns move, promote or are captured, and saves it in the move undo record. The correction table uses only lower bits, so the full scan and the incremental value select the same bucket. No TT key, correction formula, move ordering, pruning or evaluation weights changed. [Quiescence opportunity screen](../net4-qsearch-staging/REPORT.md) · [Candidate patch](candidate.patch)

Validation compared the stored key with a full recomputation on 588 FENs, 19,090 legal moves and 19,087 replies. The cases include 36 promotions, six en passant moves, 38 castles and 831 double pawn pushes. The board and state restored after 921 rejected moves and after every legal undo. The key also survived 574 null-move make/unmake checks. Every legal child passed the normal position hash comparison, and each original legal move set agreed with python-chess. [Validator](validate.py) · [Validation counts](validation.json)

## Ryzen results

| Fixed-depth measure | Result |
| --- | ---: |
| Position pairs | 42 across 21 distinct roots |
| Matched move, score and node count | 672/672 completed iterations |
| Median elapsed reduction | 5.99% |
| Median process CPU reduction | 3.94% |
| Median elapsed reduction by repeat | 6.49%, 5.54% |
| Median elapsed reduction on routine roots | 6.32% |
| Pairs faster | 35/42 |
| Single uncached import per arm | 15.96 s pin, 15.40 s candidate |

The equal-time screen used 24 non-overlapping positions, 12 prior losses and 12 win/draw controls. The candidate completed one extra iteration on six positions and reached the same last completed depth on the other 18. All 516 overlapping completed iterations matched exactly. All 48 searches reached the hard stop. The greatest measured root elapsed time was 1500.91 ms. The phase used deeper searches and different positions from the fixed-depth run, so the throughput figures describe their separate tests.

The only changed move was on Azure Net 4 game 36. The pin reached depth 18 and chose `d7f7` from a partial next iteration. The faster candidate completed depth 19 and chose `d8g8`. Stockfish 18, with each move scored separately and a cleared hash, preferred `d7f7` by 186 cp at depth 20 and 290 cp at depth 22. In both arms the completed depth-18 move was `h8h7`. This shows that a faster search can cross a time boundary and change a move even when the recorded search up to that point is identical. Both the worse move and the throughput gain belong in the evidence.

[Fixed-depth data](fixed-summary.json) · [Equal-time data](timed-summary.json) · [Stockfish grades and timing checks](move-quality.json)

## Decision

The fixed-depth result clears the 2% speed gate in both repeats. The isolated candidate is worth testing against the pin in paired games on the Ryzen with equal clocks, counterbalanced colours, fixed openings and a predeclared stopping rule. A representative external opponent is useful for checking that a gain transfers to the competition field. Prefer game outcomes to another fixed-depth timing pass or a decision based on game 36 alone. The shared baseline and competition build are outside this local experiment. Search selectivity still has a larger upside if a failure mechanism can be shown to generalise, and the staging and broad LMR negatives narrow that work.

## Reproduce

Source `5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38`, Net 4 SHA-256 `e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`, default search parameters, 128 MiB TT. Each arm used one thread, on six physical AMD Ryzen 5 5600XT cores bound to CPU IDs 0, 2, 4, 6, 8 and 10. Windows, Python 3.14.2, Numba 0.64.0, NumPy 2.4.3 and `chess` 1.11.2. The fixed run paired the arms on the same lane in ABBA and BAAB orders. The timed run used AB and BA, hard stops and no search rescue. Cases with FEN prefixes primed up to three previous own turns at depth 8. Direct temperature and competition-platform performance were outside the test.

In a fresh experiment directory, copy `prepare.py`, `bench.py`, `validate.py`, `grade.py` and `equal-time-plan.json`. Supply the two frozen case files from their saved locations outside that directory.

```powershell
python -B prepare.py <Sage-repo> <frozen-fixed-cases.json> <frozen-timed-cases.json>
python -B bench.py run warm
python -B validate.py
python -B bench.py run fixed
python -B bench.py summarize fixed
python -B bench.py run timed
python -B bench.py summarize timed
python -B grade.py <Stockfish-18-AVX2-executable>
```

[Pinned plan and source hashes](plan.json) · [Equal-time protocol](equal-time-plan.json) · [Fixed cases](fixed-cases.json) · [Held-out cases](timed-cases.json) · [Worker logs and raw results](raw/)
