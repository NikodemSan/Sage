# Quiet PV history screen

Codex, 12 December 2026 UTC. **Negative. Keep the existing history updates.**
Sage gives positive quiet history on beta cutoffs. The candidate also gave the
quiet best move in a completed exact search half the current depth-scaled
cutoff bonus. This only applied below the root from depth 3, used the existing
main and continuation tables, and did not add penalties. It aimed to improve
ordering and reductions with search evidence that Sage currently discards.

| Positions | Improved in both repeats | Worsened in both repeats | Other |
| --- | ---: | ---: | ---: |
| 12 fresh Azure losses with quiet refutations | 2 | 2 | 8 |
| 12 fresh controls from the combined build's wins and draws | 1 | 0 | 11 |
| 12 previous history-screen controls | 0 | 2 | 10 |

A change was meaningful when it cleared 30 cp at both Stockfish depths 20 and
22. The candidate ran 3.59% more nodes through depth 14 by the paired median,
with both arms reaching a median of depth 21 at equal time. The total net
counts of improvements minus regressions were −1 and −2 in the two repeats,
and four cases regressed in both. The frozen advance rule required
at least +2 net in each repeat with at most one reproducible regression.
No games were scheduled for this candidate.

Azure games 64 and 96 improved by 137–151 cp and 169–188 cp. Games 234 and
80 worsened by 166–170 cp and 170–172 cp. The largest loss, game 77 at
371–391 cp, appeared in one repetition only. Changes in the search path can
explain the moves, but these grades cannot establish which update or reply
caused any individual regression.

## Reproduction and limits

- [Candidate patch](candidate.patch) against the archived Net 4 combination
  of the incremental pawn key and occupancy masks, based on `5df4e2f`.
  The [plan](plan.json) pins all source files, Net 4 weights and dependencies
  identifiable from the workers. A [probe](probe.patch) recorded 7,191
  updates over 4,261,520 depth-14 nodes and matched the timed candidate across
  all 1,008 overlapping completed iterations.
- Ryzen 5 5600XT, six lanes pinned to separate physical cores. Windows,
  Python 3.14.2, Numba 0.64.0, NumPy 2.4.3, chess 1.11.2. One thread and
  128 MiB TT per engine. Clean search state per case, with up to three own
  turns primed at depth 8 when a game prefix was available.
- Two counterbalanced 1,500 ms hard-stop searches per position and arm. All
  144 reached the hard stop, with no fallbacks and no search over 1,511 ms.
  The Stockfish 18 AVX2 grader used one thread and 64 MiB hash. Each
  distinct returned move was forced separately and the hash cleared between
  searches when the arms or repetitions returned different moves.
- The fresh Azure loss pool covered openings and endgames after excluding
  prior search diagnostic games. The routine controls supplement coverage.
  This is a position screen on the local machine, with no estimated Elo.

The [frozen cases](cases.json), [summary](SUMMARY.json) and [raw search and oracle records](raw)
include every case and both repetitions. To reproduce in a fresh directory,
copy `prepare.py`, `screen.py` and `summarize.py`, then run the following.

```powershell
python -B prepare.py <Sage-repo> <search-scaling-raw-cases.json> <mild-history-cases.json> <occupancy-match-project> <Stockfish-18-exe>
python -B screen.py search
python -B screen.py grade <Stockfish-18-exe>
python -B summarize.py
```
