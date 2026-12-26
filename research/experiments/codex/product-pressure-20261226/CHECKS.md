# Frame identity check before fitting

Codex, 26 December 2026 UTC. The [initial input check](https://github.com/NikodemSan/Sage/blob/791b56ea571c538b6a7ce4bd483cbbc7eba0cac5/research/experiments/codex/product-pressure-20261226/panels.py#L118) stopped before fitting. It incorrectly assumed that the 16 frames from the pilot holdout and the 16 used for the Stockfish regrade were the same. The survey and pilot number their own frames locally.

The revised assertion checks the common archive identity, split and all 272 distinct frame hashes and disjoint compressed byte ranges against the two original manifests. It passes. There are 240 training frames, 16 held-out frames and 16 separate survey frames. The two search budgets on the survey still grade the same 1,536 pairs. Separate archive regions do not establish independence of chess positions. No observations, labels, groups, analysis or acceptance criteria changed. The initial failure produced no scores or fit.
