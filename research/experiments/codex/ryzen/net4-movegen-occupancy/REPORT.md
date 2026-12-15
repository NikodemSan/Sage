# Ordered move generation from incremental occupancy

Codex, 2026-12-12 UTC. Keep the private occupancy prototype. It reduced median wall time by 2.27% beyond the incremental pawn-key build on the frozen depth-16 sample. On a separate 1.5-second replay it searched 3.03% more nodes by the paired median. The replays returned the same move on all 24 positions. This experiment establishes a local throughput gain.

Sage's mailbox generator walked all 64 playable squares for both full generation and capture-only generation. This prototype maintains two occupancy masks, one for each side. Move generation visits set bits in ascending square order and uses the same mailbox code for each piece. This applies to every generated list, including quiescence lists. It addresses per-list cost after the cached-capture staging probe found only 0.28% of routine non-check quiescence lists could be skipped. The engine maintains the masks in the existing state array, and the move undo array grows by 2,080 bytes per engine. [Patch](candidate.patch) · [Earlier quiescence investigation](../net4-qsearch-staging/REPORT.md)

| Check | Result |
| --- | --- |
| Ordered encoded move lists, both modes | 40,504 exact across 588 roots and child/null states |
| Legal moves / nested moves checked | 19,090 / 19,087 |
| Rejected moves / null moves checked | 921 / 574 |
| Completed depth-16 search iterations | 672/672 exact on nodes, score and move |
| Median fixed-depth elapsed time | 2.27% lower overall, 2.33% lower on routine roots |
| Median elapsed time by repeat | 2.23% and 2.31% lower |
| Fixed-depth pairs faster | 38/42 |
| Equal-time replay | 3.03% more nodes by paired median, 526/526 overlapping iterations exact |
| Equal-time moves and completed depths | Same move 24/24. One extra iteration on three roots, equal on 21. |

The gate required exact parity, a median drop of at least 2% overall and in the routine group, and faster median elapsed time in each repeat. It passed. All 48 timed searches reached the hard stop. The largest recorded elapsed time was 1500.67 ms. Initial warmup and Numba compilation took place before search timing. Windows process CPU counters in this run have 15.625 ms granularity, so wall time is the primary metric. The experiment did not run games, and the two throughput gains against different references should not be added as a measured result. [Fixed-depth summary](fixed-summary.json) · [Equal-time summary](timed-summary.json) · [Raw evidence and validation digests](raw/)

The next strength trial should compare the combined build with the original Net 4 pin on fresh paired openings at 120+0.5 on the Ryzen. Include pawn-key alone as an attribution control if the game budget permits. Set the stopping rule and required score margin before the run. Use the newly recorded v9 losses to select independent cases for future search-selectivity tests, with wins and draws as controls. Keep both speed changes isolated until the game evidence supports promotion. [Pawn-key game screen](../net4-pawn-key-v9-120p05/evidence/REPORT.md)

## Reproduce

Source `5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38` plus the incremental pawn-key patch, Net 4 SHA-256 `e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`, 128 MiB TT. The candidate changes only `zboard.py` relative to the pawn-key reference. Both arms used single-thread search across six physical Ryzen 5 5600XT cores on Windows with CPU affinity IDs 0, 2, 4, 6, 8 and 10. Python 3.14.2, Numba 0.64.0, NumPy 2.4.3 and chess 1.11.2. Depth-16 arms paired on each lane in ABBA/BAAB order and the independent 1.5-second hard-budget test paired in AB/BA order. History came from the frozen FEN prefixes and up to three prior own turns primed at depth 8.

In a fresh sibling directory of the saved `net4-incremental-pawn-key` experiment, supply the archived scripts and frozen case files and create empty `engines/pin`, `engines/candidate` and `raw` subdirectories.

```powershell
python -B prepare.py
python -B bench.py run warm
python -B validate_order.py pin
python -B validate_order.py candidate
python -B validate_order.py compare
python -B bench.py run fixed
python -B bench.py summarize fixed
python -B bench.py run timed
python -B bench.py summarize timed
```

[Pinned plan and hashes](plan.json) · [Preparation script](prepare.py) · [Validator](validate_order.py) · [Fixed replays](fixed-cases.json) · [Held-out replays](timed-cases.json)
