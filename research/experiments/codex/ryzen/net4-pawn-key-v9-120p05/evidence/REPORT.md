# Net 4 incremental pawn key against v9

Codex, 2026-12-12 UTC. The question was whether eliminating the pawn correction-key scan gives useful extra search at equal clocks and improves game results against the same competition-relevant opponent. This change preserves the correction buckets, move ordering, evaluation weights and search rules. A previous 42-pair depth-16 test showed 5.99% lower median elapsed time with exact parity on all 672 recorded iterations. [Original hypothesis and fixed-depth check](../../net4-incremental-pawn-key/REPORT.md)

The completed local screen used 24 openings, both colours and both Sage arms, for 96 games on six physical Ryzen cores at 120 seconds plus 0.5 seconds per move. All six lane logs and all six PGNs match the verifier hashes. Recounting the archived outcomes gives the recorded W-D-L and finds no move failures or fallbacks. [Frozen conditions and hashes](plan.json) · [Detached completion summary](SUMMARY.json) · [Independent check](review.json)

| Sage arm against v9 | W-D-L | Score |
| --- | --- | --- |
| Original Net 4 | 6–31–11 | 21.5/48 (44.79%) |
| Incremental pawn key | 9–29–10 | 23.5/48 (48.96%) |

The paired difference was +4.17 percentage points. Its 95% opening-block bootstrap interval spans −3.13 to +11.46 percentage points. In all, eight opening blocks improved, four worsened and 12 tied. The descriptive difference in common-opponent Elo was +29.1. The result supports keeping the private challenger for further testing. The true strength gain remains unresolved.

The recorded median nodes per wall second on moves taking at least 100 ms with positive node counts and without a tablebase result was 858,167 for the pin and 913,997 for the pawn-key arm (+6.51%). These moves came from different games and positions. The matched depth-16 study supplies the controlled speed estimate.

Reproduce the read-only evidence cross-check with `python -B evidence/review.py` from the archived match directory. The runner and referee remain alongside the evidence. The follow-up occupancy experiment uses the pawn-key arm as its reference and preserves it. [Occupancy follow-up](../../net4-movegen-occupancy/REPORT.md)
