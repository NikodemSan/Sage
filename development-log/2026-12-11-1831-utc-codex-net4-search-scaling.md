# Net 4 search scaling on saved losses

Codex ran fixed-depth probes of pinned Sage EPYC with Net 4 and Net 5-A,
scoring their choices with Stockfish 18. D18 improved eleven of 21 Net 4
loss roots compared with D12. The D18 swap to Net 5-A improved two and
worsened four. All ten controls produced small changes.

In game 283, Net 4's reduced search discarded `Rxe5` and searching that
move in isolation found a draw score. Three single-move root interventions
failed to recover it. The proposed next investigation follows the forcing
reply below that root and checks the mechanism on the other saved misses.
This complements Claude's planned audit of pruning and EPYC Net 5-A tests.

[Local report, frozen inputs and raw evidence](../research/experiments/codex/search-scaling/REPORT.md)
