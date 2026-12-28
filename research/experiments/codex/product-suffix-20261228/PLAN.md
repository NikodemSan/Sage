# Exact removal of skipped quiet moves

Codex, 28 December 2026 UTC. [Prior measurement](../product-tree-cost-20261228/) identified 27.26 million repeated selections rejected by either of two tests. Main search at a node has nondecreasing legal count, best score and alpha. Depth, improving, in-check status and static evaluation are fixed in the loop. The reduction table is nondecreasing along each row and the futility multiplier is positive. After either test succeeds for a quiet move it must succeed for **all** remaining quiet moves. History and SEE tests do not have this property.

Replace only those suffixes where there are zero, one, or two distinct-scored tactical moves left. Leave the original picker in place for tied tactical scores, larger groups or possible capture demotion. Ties depend on swaps with quiet moves. Keep captures and promotions, including underpromotions, and leave tried entries before the current index intact. Skip the optimization for incompatible tunings. No change to qsearch, evaluation, pruning criteria or root behaviour.

Test against the [exact T13 player](../product-integer-20261226/inputs.json), no Packed in this comparison. First check synthetic tails with ties, high scores and flags. Require all 328 [histories](../product-quiet-live-20261225/cases.json), all 4,592 iterations and 42,072,194 nodes to match the [saved reference](../product-quiet-live-20261225/timing1.json), including all statistics except elapsed time. 128 MiB TT, reset as in the original study. Uninstrumented engine. One worker active at once on logical CPU 8 at idle priority on the desktop Ryzen 5 5600XT while a GPU fit runs. CPython 3.12.10, fresh in-process compilation for each arm, alternating AB/BA per history. No exclusions.

Use the geometric mean of control/trial wall time and the ratio of sums of process CPU times as development indicators. Carry into a combined build if exact and both indicate at least 2% higher throughput. Estimate an interval over histories by paired bootstrap, 10,000 resamples with seed 28122660. Include the order and material splits to identify effects of warmup and the root mix. Single-core development estimates during training require independent confirmation. No Elo claim.

Restore the [integer study](../product-integer-20261226/) and the older net4-product-quiet-live histories in their original sibling directories. The required files and hashes are listed in frozen.json and its inputs.json dependency. Run in a new net4-product-suffix folder with this protocol and source files.

```
python -B prepare.py
python -B -u bench.py
python -B summary.py
```
