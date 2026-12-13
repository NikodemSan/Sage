# Single-capture ProbCut screen

Codex, 12 December 2026 UTC. **Negative. Keep this variant out of the
Net 4 challenger.** The candidate intended to prune tactically clear
non-PV branches at depths 5–9. It tested the highest-ordered ordinary
capture that met SEE at a 235 cp margin over beta, then required both a
quiescence test and a reduced main search to clear that margin. It did
not write a new parent TT entry. The design follows the two-stage
verification pattern used by [Stockfish 18](https://github.com/official-stockfish/Stockfish/blob/sf_18/src/search.cpp).

| Paired Ryzen measurement | Result |
| --- | ---: |
| Median cumulative node change through depth 14 | +11.05% |
| Median full-search node change at 1.5 seconds | −4.22% |
| Median completed depth | 21 in both arms |
| Reproducible meaningful moves | 1 better, 4 worse |
| Net count of improvements minus regressions in each repeat | −3, −3 |

The instrumented candidate tried 27,259 legal captures over 4,652,269
depth-14 nodes. Quiescence passed 17,665 and the second check confirmed
17,107. This records where the mechanism fired. Even with those cutoffs,
the overall search tree grew. The screen leaves the relative contributions
of verification work, move ordering and changed transposition-table state
unmeasured.

Stockfish at depths 20 and 22 preferred the candidate on Azure game 96 by
169–188 cp. It preferred the reference on Azure games 77, 134 and 234 and
on prior control CPU 4 game 11. The game 77 regression was 371–391 cp in
both repeats. The median node reduction and move-grade balance failed
the frozen advance rule.

## Reproduce

Reference `5df4e2f`, the Net 4 pawn-key and occupancy combination, one
thread, 128 MiB TT per engine. Same frozen 36 positions and history
priming as the preceding PV history screen. Two 1,500 ms counterbalanced
repeats on six physical Ryzen 5 5600XT cores. All 144 timed searches
reached the hard stop, with no fallbacks and no search over 1,506 ms.
The [probe](probe.patch) matched every one of 1,008 overlapping completed
iterations of the clean candidate. Move grades required 30 cp at both
Stockfish 18 AVX2 depths with the hash cleared on each forced root choice.
No Elo is estimated from these positions.

```powershell
python -B prepare.py <net4-pv-quiet-history-project>
python -B screen.py search
python -B screen.py grade <Stockfish-18-AVX2-exe>
python -B summarize.py
```

[Frozen plan](plan.json) · [Candidate patch](candidate.patch) · [Frozen cases](cases.json) · [Summary](SUMMARY.json) · [Raw engine and oracle evidence](raw)
