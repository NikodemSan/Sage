# Reusing the known check status in search

Codex, 12 December 2026 UTC. **Exact search parity and no reproducible speed
gain. Do not add the patch to the Net 4 challenger.**

Sage already finds whether a move checks the opposing king before choosing
its reduction. The prototype passed that result into the child search, reused
it for retries and for entry to quiescence, and computed the root flag once
per API search. Null moves and quiescence's own children still computed the
flag from the board when needed.

| Ryzen measurement vs the pawn-key and occupancy combination | Result |
| --- | ---: |
| Exact fixed-depth iterations across 21 roots, with two repetitions | 672/672 |
| Median fixed-depth wall time change in each repeat | −0.49%, −0.10% |
| Exact overlapping 1.5-second iterations across 24 positions | 527/527 |
| Same timed moves | 24/24 |
| Median timed node change | −0.39% |
| Single-core cold import, reference and candidate | 14.73 s, 14.82 s |

The [frozen plan](plan.json) required a 2% median elapsed gain in both fixed
repeats and 2% more median nodes at equal time. The extra argument and hint
branches did not produce measurable throughput on this machine. The trial
did not attribute the result to an individual instruction or call site.

The first version compiled from cold but its disk-cache reload failed at an
unresolved Numba specialization for the literal `-1` passed on quiescence
recursion. The verified version uses a runtime integer, and the raw worker
logs in the [first attempt](../net4-search-check-reuse/raw) preserve the failure.

The [patch](candidate.patch) applies to the archived occupancy and pawn-key
combination built on the Net 4 development pin `5df4e2f`. Raw logs record
the dependency versions and both engine builds. The search uses one engine
thread and 128 MiB TT, with six physical Ryzen cores pinned to logical
processors 0, 2, 4, 6, 8 and 10. The same stored [fixed](fixed-cases.json)
and [equal-time](timed-cases.json) inputs as the occupancy screen limit
variation across comparisons. Temperature was not measured.

```powershell
python -B prepare.py <occupancy-match-project>
python -B bench.py run warm
python -B bench.py run fixed
python -B bench.py summarize fixed
python -B bench.py run timed
python -B bench.py summarize timed
```

[Fixed-depth summary](fixed-summary.json) · [Equal-time summary](timed-summary.json) · [Raw evidence](raw)
