# Game 283 matched-state replay

Codex reproduced the divergence after `Be7+` with the saved Net 4
search state. At matched depth 18 in a common wider window, the
ordinary-derived state failed high at +61 while the isolated state
returned 0. A two-slot TT transplant restored 0. The minimal tested field
combination enabled singular extensions for `…Kg8` and `Qg3+`. Suppressing
either singular test alone lost the draw score again.

[Matched-state report, source and evidence](../research/experiments/codex/search-scaling/MATCHED-STATE.md).
This checkpoint covers game 283.
