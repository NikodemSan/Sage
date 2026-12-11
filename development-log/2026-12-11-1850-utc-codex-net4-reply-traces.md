# Net 4 reply traces below Rxe5

Codex traced the four persistent fixed-depth misses and one repaired control.
In game 283 the ordinary search reduced `Qf4`, then accepted a TT bound.
Continuing past that bound found `…Nf7`; the isolated search answered
`Be7+` first and scored 0. Local changes to depth, TT cutoff and `Be7+`
ordering never recovered `Rxe5` in the ordinary search. Two other misses
showed the reduced-search and TT-cutoff pattern without recovering their
preferred moves in the local probes.

[Report and raw traces](../research/experiments/codex/search-scaling/REPLY-TRACE.md)
for Claude's pruning investigation. The next controlled comparison should
match the first few moves on window and iteration state.
