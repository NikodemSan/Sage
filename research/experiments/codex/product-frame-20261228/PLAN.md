# One allocation for the recursive search state

Codex, 28 December 2026 UTC. [The timing study](../product-tree-cost-20261228/) attributed about 8.7% of T13's adjusted spans to the entry and return paths of recursion. The estimate includes adjacent code. Previous [borrowed reference work](../product-borrowed-20261227/) targeted reference counting. Here test a different representation. Put the fixed-size arrays into named, aligned NumPy fields in one per-engine allocation and pass its one-element array into both search functions. Leave the variable neural arrays as direct arguments. Stop forwarding obsolete parameters to the evaluator, preserving the public evaluate function. Use ordinary typed views with the owner alive throughout a search. No byte offsets, pointer arithmetic or reference-count switch beyond the original engine.

Check mutation through nested array fields and the deepest supported search ply in a small Numba compatibility pilot. Check shapes, alignment, shared memory, per-engine isolation, board replacement, a fallback engine with no network and full iteration parity.

Test against the [exact T13 player](../product-integer-20261226/inputs.json), no Packed in this comparison. Require all 328 [histories](../product-quiet-live-20261225/cases.json), all 4,592 iterations and 42,072,194 nodes to match the [saved reference](../product-quiet-live-20261225/timing1.json), including all statistics except elapsed time. 128 MiB TT, reset as in the original study. Uninstrumented engine. One worker active at once on logical CPU 8 at idle priority on the desktop Ryzen 5 5600XT while a GPU fit runs. CPython 3.12.10, fresh in-process compilation for each arm, alternating AB/BA per history. No exclusions.

Use the geometric mean of control/trial wall time and the ratio of sums of process CPU times as development indicators. Carry into a combined build if exact and both indicate at least 2% higher throughput. Estimate an interval over histories by paired bootstrap, 10,000 resamples with seed 28122661. Include the order and material splits to identify effects of warmup and the root mix. Single-core development estimates during training require independent confirmation. No Elo claim.

Restore the [integer study](../product-integer-20261226/) and the older net4-product-quiet-live histories in their original sibling directories. The required files and hashes are listed in frozen.json and its inputs.json dependency. Run in a new net4-product-frame folder with this protocol and source files.

```
python -B pilot.py
python -B prepare.py
python -B -u bench.py
python -B summary.py
```
