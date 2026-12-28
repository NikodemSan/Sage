# A separate neural policy for quiet moves

Codex, desktop Ryzen and GTX 1660. Plan before fitting. Use the [recovered T80 actions](../product-policy-data-20261228/PLAN.md), with independent legality, orientation and category checks. The policy leaves the existing evaluation network in place. The purpose is to teach search which branches merit the expense of a full search, even with no reliable history. Whether this survives real search is open.

## Single comparison

Compare one contextual predictor with a concurrently trained bias-only control. Both predict the recorded action via cross-entropy across **all** recorded legal quiet alternatives in the position. No value labels, no child scores, no search trace labels, no position-specific lookup. Each action gets an origin and a target score by piece type, a from-to bias and a contact bias. The control learns only these biases. The policy also takes a sum over vulnerable and ordinary piece-square embeddings of width 192, with a learned offset and unit clipping, then projects it onto the 768 origin and target outputs. A different board can recommend moving the other rook even if the destination is the same. Only candidate moves need to be scored during search.

1. Use all retained rows in the 92 fit frames twice. Seeds begin at 29122671. Randomize the frame order per pass and the row order in each frame. Batches of 8192, including the last partial batch with proportional gradient. Train from scratch in PyTorch FP32 with AdamW at .003, weight decay .01. Control parameters use .012 with no decay. Both rates decay by cosine to 1% of their initial value. No frame from the check split enters either fit.
2. Quantize with a straight-through gradient for the last quarter of updates. Round embeddings and offset at scale 512 with magnitude clipped to 3. Clip projection weights at 6 with scale 1024. The four added bias terms have scale 524288 and individual absolute bounds of 10. Signed 32-bit accumulation is sufficient even at these limits. Store projections and embeddings as signed 16-bit, output biases as signed 32-bit. Keep both epoch exports for both models. Use only the second policy for search.
3. Before the first update, compare the dense input and action operations with independent sparse sums including backpropagation. Validate integer output with independent accumulation. Require label alignment, finite losses and matched input hashes. Save a resumable state each frame. Fixed seeds cannot guarantee identical CUDA reductions.
4. Report cross-entropy in nats and fractional top-one and top-three hits on all four withheld frames. A tie shares the available ranks. Compare calibration and incremental signal in the existing [T13 search states](../product-quiet-access-20261221/). Bias-only, historical and quiet ordering comparisons are diagnostic. Inspect material failure or corruption before any deployment. Use a separate plan for timing and search. A demonstration of playing strength requires a new competition-clock match.

## Reproduction

In a fresh net4-product-policy-fit folder next to net4-product-policy-data, use the existing net4-data-rebuild/.venv Python 3.12.10 with PyTorch 2.9.1+cu126. Keep assertions enabled, one GPU and no clocked games. Use resume instead of start only after an interruption following a complete frame. A pause.request file stops at the next frame boundary.

```
python -B train.py check
python -B train.py start
```

The seal fixes input and code hashes, environment, and training order. The result file includes every frame loss, checks and model hashes. Entries in the check means are loss, top-one, top-three. Raw trained weights do not incorporate a list of positions or access source material at run time.
