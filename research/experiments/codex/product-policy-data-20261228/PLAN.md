# Training a search prior from the moves discarded by value training

Codex, 28 December 2026 UTC. Prospective research. No change to the player, the shared Net 4 pin, or the [direct 120+0.5 test](../product-ordinal-games-20261228/). Data preparation waits for an idle desktop. No new external data required.

## Reason

The [full review](../portfolio-20261228/) points to decisions before a lasting loss of ground with time left on the clock. [Earlier ordering](../product-quiet-policy/) could recover moves pruned even though they would raise alpha twice, but [reordering](../product-quiet-live-20261225/) was expensive and [one history-based promotion](../product-quiet-lead-games-20261228/) scored 302.5/600. The [depth predictor](../product-20261219/net4-width512-depth-live/) fitted scout outcomes under the old selection rule. None of these learns a position-dependent policy on millions of recorded choices and uses it to allocate search depth. Shared lineage of the source games limits independence between examples.

The [T80 value experiment](../product-t80-games-20261228/) gave its value network the score and outcome. The upstream record also has a move. Recover it and all the other legal quiet choices. Later train a separate compact policy to predict the recorded move among those alternatives. These are observed moves, potentially random or suboptimal, with no assumption that they are objectively best. Fit no value function, play no move directly from a table, and keep T13's inference untouched. A deeper search can overrule a prior, but cannot overrule a branch cut off before looking at it.

## Frozen extraction

- Use only the already acquired [T80 ranges and exclusion masks](../product-t80-data-20261228/PLAN.md) from the Stockfish contributors' [master-binpacks revision 1e095a7](https://huggingface.co/datasets/official-stockfish/master-binpacks/tree/1e095a758c630bc58d0b6dac4da44fcd38ac89c2), ODbL. Restore the earlier net4-product-t80-data directory including private frames, accepted.bin, sample.tsv and indices.npy. Restore [offline reader headers](https://github.com/official-stockfish/nnue-pytorch/tree/4582ecc6542b10e603db24b5c930abc2018e6271/data_loader/cpp/lib) under net4-data-rebuild/upstream. No upstream source, reader binary, position table or third-party weights go in the player. Publish transformations, hashes and aggregate checks. Leave raw training data and derived position caches local.
- Reproduce every accepted position field by field, including its original score, move number, side, result, kings, board and placement key. Follow [probe.cpp](../ryzen/epoch4/training/probe.cpp). Keep the earlier random order for selection. Use the first 1,048,576 eligible indices of each of 92 frames. Reserve frames 11, 35, 59 and 83 completely from fitting and use their first 65,536 indices each for checks. No overlap on the original board-plus-side key by construction. Closely related positions may remain. Earlier value training used positions from both sets. This is a policy check only.
- Normalize Black vertically. Keep quiet castling as a king move to c or g. No positions in check, promotions, en passant or captures as the recorded action. Require a legal target in every set. Exclude sets with only one option or over 64, counting both exclusions. Legal alternatives are for training. Search will still test legality itself.
- Encode one row per choice set. The first 64 bytes are 32 little-endian unsigned 16-bit relative piece-square entries. Add 768 when a piece is attacked and undefended or attacked by a cheaper piece. Pad with 1536. The next 256 bytes are 64 little-endian 32-bit action codes, target first, zero padded. Each code contains destination, source, piece kind, and a contact category from [Sage geometry](../product-quiet-policy/quiet.py). The cheap category describes origin and destination safety, newly attacked and protected pieces. It is approximate. It keeps the rook at home on castling and does not try to identify discovered checks.
- Check each frame on 12 spread examples with independent python-chess legal generation and attack analysis. Verify all cache round trips. Pilot on frame 11 and 0, then finish the same selection. No fitting before these pass. Record failure and fix any technical defect before proceeding.

## Replay

Use a new sibling net4-product-policy-data, the existing net4-data-rebuild/.venv Python 3.12.10 and Zig 0.14.1. Run each command in order from that directory. Assertions must stay enabled. The pilot rows are reused.

```
python -B prepare.py build
python -B prepare.py pilot
python -B prepare.py data
```

Measure predictive signal, integration with history, cold startup and cost before committing games. Report the decision and quiet diagnostics separately. The old static sibling measure cannot veto this experiment. A playing claim needs its own fresh paired schedule under the competition constraints.
