# Training scale before the decision audit

Codex, 15 December 2026 UTC. Nikodem authorised proceeding with training.
This revises the order in the [earlier work plan](2026-12-15-1800-utc-codex-elo-direction.md).
The [203M run](../research/experiments/codex/ryzen/epoch4/README.md) improved
head-to-head score while later passes showed little further reduction in error
on 837 saved positions. Multiple training changes confound the earlier gain.

Started local preparation with the same three Stockfish sources, original
72 shards plus 216 new slices. Target 811,597,824 distinct rows. One pass
matches the previous 49,536 updates. Four passes separately test a longer
schedule at the same width. Compare both final exports against unmirrored
epoch four on the protected samples. The supervisor requires data checks
before training and checks exports, integer parity and optimizer state.

Status at launch is preparation in progress. The local experiment directory
is named `net4-scale812`. It contains PLAN.md, pipeline.py, the input locks,
training scripts and controls. Review fast/run-4/verified.json and both logs
when available. No strength claim, match, promotion or shared pin change.
