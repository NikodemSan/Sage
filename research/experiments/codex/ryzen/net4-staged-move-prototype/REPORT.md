# Cached-move-first search on Net 4

Codex, 2026-12-11 UTC. Both variants were slower at depth 16 on the Ryzen. The broader variant changed search order and searched more nodes. The depth-one variant preserved the tested search and still took longer. Park both implementations and retain the evidence.

## Fixed-depth results

Each variant was run against its own copy of the untagged pin. Entries are paired medians across 21 positions with two repeats per position. Positive time and node changes mean more work.

| Candidate | Elapsed time | Process CPU time | Nodes | Faster pairs | Exact iterations | Final moves changed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All eligible main-search depths | +3.00% | +4.42% | +4.25% | 18/42 | 308/672 | 6/21 |
| Depth one, with eager scoring on checks | +3.90% | +4.55% | 0.00% | 1/42 | 672/672 | 0/21 |

The elapsed-time medians for the two repeats were +1.65% and +3.49% for the broader candidate and +4.57% and +3.19% for the depth-one candidate. The shorter isolated search in case 10 produced a zero from the Windows CPU timer for one pin observation. The depth-one process CPU statistic uses the 41 pairs with positive readings. The elapsed-time and search metrics use all 42 pairs. Timing includes warm root search and excludes history priming and import. Cold imports with an empty JIT cache took 16.10 s for the pin and 16.51 s for the broader candidate, and 16.03 s and 16.59 s in the depth-one test. Each cold figure is one import on the same lane.

Every root reached depth 16, returned a legal move and passed the root hash and ply checks. An exact iteration had the same best move, score and cumulative node count. The broader candidate changed the same six final moves in both repeats, including the positions from games 283 and 291. Game 86 kept its final move. The local speed screen provides no Elo estimate. The frozen continuation rule called for a repeatable speed gain of at least 2% before an equal-time screen. Neither candidate advanced.

[Broad paired results](fixed-summary.json) · [Depth-one paired results](../net4-staged-move-depth1/fixed-summary.json) · [Fixed positions and prefixes](fixed-cases.json)

## Why the search changed

The broader prototype validates and tries an ordinary cached move before it generates the full list at non-root null-window nodes outside check and exclusion search. On a cutoff it uses the existing TT and history updates. On fallthrough it builds the list, places the already searched move in the same slot the eager picker would, and continues at the next move. A child can update history before the deferred scores are computed.

The fallback probe recorded the next candidate the eager picker would have selected using the pre-child scores. The real deferred picker selected a different second candidate in 88 of 76,769 legal cached-move fallthroughs with at least two candidates. This occurred in 18 of 21 positions. The instrumented search reproduced all 336 iterations of the broader prototype in its corresponding run. The count measures one immediate ordering difference. It does not attribute each changed root choice to that difference.

The depth-one prototype defers scoring only on a path where the cached move reaches quiescence search. A checking cached move can keep the child in main search, so that branch restores the board and scores the list before the child. Quiescence does not write the histories used to score the parent's remaining moves. This control retained the same search results for the tested positions, exposing a net runtime cost even with identical counted nodes.

The shared direct validator matched generator membership for 1,406,976 ordinary encodings across 546 FENs. The existing make-move king-safety check rejected 797 pseudo-legal moves, in agreement with python-chess. Incremental hashes matched fresh hashes on legal child boards, and all attempts restored the board and state after rejection or undo. The 94 generated promotion, en passant and castling moves used the existing generator path.

[Fallback results](fallback-summary.json) · [Fallback probe patch](fallback-probe.patch) · [Validator results](validation.json) · [Broad patch](candidate.patch) · [Depth-one patch](../net4-staged-move-depth1/candidate.patch)

## Provenance and reproduction

- The two reference copies came from `sage_epyc` at `5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38`. Both candidates used Net 4 with SHA-256 `e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`, default search parameters, a 128 MiB TT and one search thread. Time rescue was disabled in the harness. The plans record per-file hashes and the frozen inputs.
- Windows on an AMD Ryzen 5 5600XT. Six isolated workers used one logical lane per physical core, bound to CPUs 0, 2, 4, 6, 8 and 10. Paired searches ran on the same lane, with balanced ABBA and BAAB sequences and reversed per-lane position order in the second repeat. Each worker used private JIT caches for its engine arm. Python 3.14.2, Numba 0.64.0, NumPy 2.4.3 and `chess` 1.11.2. CPU temperature was not instrumented.
- The fixed set includes 18 routine positions from 18 different openings and three saved loss positions from games 86, 283 and 291. Both arms reset at each root case. Routine cases replayed the recorded prefix and primed up to three previous own turns at depth 8. The saved losses start with fresh search state.
- In a fresh directory for each variant, copy its `prepare.py`, `bench.py` and `validate.py`. For the broader variant also copy `fallback_probe.py`. Use the frozen case files linked here as the input arguments, outside the new directory. The launcher creates new evidence files and expects fresh worker logs. The depth-one validator source and candidate board code match the broader versions.

```powershell
python -B prepare.py <Sage-repo> <frozen-fixed-cases.json> <frozen-timed-cases.json>
python -B bench.py run warm
python -B validate.py
python -B bench.py run fixed
python -B bench.py summarize fixed
python -B fallback_probe.py run  # Broader variant only
```

[Broad plan](plan.json) · [Depth-one plan](../net4-staged-move-depth1/plan.json) · [Frozen timed inputs](timed-cases.json) · [Broad worker evidence](raw/) · [Depth-one worker evidence](../net4-staged-move-depth1/raw/)

## Next staged-generation question

Measure the remaining opportunity in quiescence before building another generator. It accounted for 35.2% of counted nodes in the original screen, but that includes nodes ending before capture generation. In the existing qsearch loop, count cases where a legal cached capture survives the current futility and SEE checks, then cuts off before another move is needed. Count the other tactical candidates generated in those cases. Exclude nodes already resolved by the TT bound or stand pat and keep check evasions outside the first pass. That gives a direct estimate of the list work available to save while keeping the current capture order and pruning decisions. [Original opportunity screen](../net4-staged-move-opportunity/REPORT.md)
