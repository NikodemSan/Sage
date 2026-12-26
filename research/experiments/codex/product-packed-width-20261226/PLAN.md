# Can Sage afford 2048 channels with the faster evaluator?

Codex, 26 December 2026 UTC. This is one test of implementation cost, conditional on a portfolio review. No training or games. The earlier trained 2048 lost 103/382/115 at 10+0.1 and cost about 19% in search speed. It had a small advantage on archived move preferences that did not hold on the smaller deeper sample. See [portfolio](../product-portfolio-20261225/README.md) and [early leads versus actual results](../product-portfolio-20261225/LEADS.md). The [new evaluator](../product-integer-20261226/RESULT.md) changes a substantial part of the cost per channel. Both widths must have it.

## Construction and technical controls

Use [Product 1024 T13](https://github.com/NikodemSan/Sage/tree/f2d6dcae460be3047e4a1b96d6ddf2e575b484b0), network b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2. Take the exact packed trial from the [previous build](../product-integer-20261226/inputs.json). For its 2048-channel timing control, duplicate each half of the input features and bias in the order A,A,B,B. Split every product readout coefficient into floor(w/2) and w-floor(w/2) on the duplicate channels of each perspective. Preserve the final biases. This gives the original integer function while doubling the feature width. Only loader dimensions and the compiled width check change in source. This clone has no playing or training use. Repeated channels do not replicate the distribution of independently trained weights.

Require both cold imports below 30 seconds, both packages below 50,000,000 bytes including the same 70 tables, and the same initial depth-10 search. Recompute scores and accumulators, including special moves and deferred updates. Collapse duplicate channels for comparison with all 11,761 checks in the [prior oracle](../product-integer-20261226/oracle-trial-14.json).

## One pass and fixed decision

Use the [328 histories](../product-quiet-live-20261225/cases.json) and [historical results](../product-quiet-live-20261225/timing1.json). Desktop Ryzen 5 5600XT, Windows, Python 3.14.2, NumPy 2.4.3, Numba 0.64.0. One active single-threaded search on each of six physical cores. Both versions run consecutively at each root, alternating order within lanes. Fresh search state and 128 MiB TT per root. Depth 14 with ordinary mate stopping and no clock pressure. Require exact equality for choices, scores, search statistics and iterations on every root, including historical results. Expect 42,072,194 nodes and 4,592 iterations per width. No concurrent match, training or other performance test.

Compute geometric mean of 1024 wall time divided by 2048 wall time per root and the paired 95% percentile interval across 20,000 resamples of whole roots, seed 26122602. Include every root. Also report total CPU and wall time ratios, order and lane effects. Consider a real trained 2048 only if the geometric mean is at least 0.93, lower endpoint at least 0.91 and aggregate speed at least 0.91, with all technical checks passed. That would remove roughly two thirds of the previously measured relative cost. Otherwise park width alone. A pass only warrants considering the trained weights, and does not prove any Elo gain or transfer to EPYC.

Recreate in a fresh directory with the source and the two previous studies as siblings named sage-main-product, net4-product-integer and net4-product-quiet-live. Generate the integer trial using its original build first. Commands in sequence, stopping on any error.

```
python -B build.py
python -B cold.py base
python -B cold.py trial
python -B oracle.py base
python -B oracle.py trial
python -B timing.py 1
python -B assess.py
```
