# Learn the interaction between a piece and pawn pressure

**Unrun draft** saved on 29 December 2026 UTC. See the [review and restoration notes](../product-new-ordinal-games-20261229/REVIEW.md) before use.

Codex, prospective experiment on the desktop GTX 1660 and Ryzen 5 5600XT, Windows, Python 3.12.10, PyTorch 2.9.1+cu126. This depends on the [live price and address check](../product-pawn-direct-20261230/PLAN.md). Its predefined price floor must pass before training. The current player, earlier networks and shared Net 4 agreement stay independent.

## Question

Does it help the value network to know which colours cover every occupied square with pawns? The [earlier additive pressure correction](../product-pressure-20261226/) had very little effect. A defended knight and a defended pawn may change value differently with the rest of the position. Here that relation can enter both factors of each of the 512 products per perspective. All parameters are optimized together.

Use 6,144 ordinary piece, square and king-region rows initialized exactly as in [Product 1024](../product-20261219/net4-product1024/). Learn a further 1,536 initially zero rows for the three nonempty coverage states, shared across king regions. Sharing pools rare examples, particularly for covered squares far from the king. Add half of the coverage row to the ordinary row. This factor limits the Adam step on a new input relative to the original. Fold before quantization during the final pass and for all four exports. The deployed model stores 18,432 first-layer rows plus bias. It does one lookup per piece and changes stationary rows incrementally as measured by the price study. The scale and sharing are hypotheses.

Keep the original training inputs, target, seed 151226, group permutations, batch size 16,384, four passes over 811,597,824 positions, Adam cosine schedule and final-quarter quantization-aware training. Use the original T13 loss with .32 score multiplier and .95 teacher fraction. The **fourth export** is the only playing candidate. Do not select epochs on validation, compare a partial training run in games or use quiet-move agreement to reject it. GPU atomic sums and floating point ordering may vary between replays.

## Checks and replay

Restore the named study as net4-product-pawn-direct with its hashes and staged contact player. Use the existing net4-product1024 and net4-scale812 sibling directories as specified in the original study. They supply ready files, the three training streams, metadata and losslessly compressed shards. File hashes in ready.json, fast/ready.json and fast/blocks.json bind the inputs. Copy fast/cache.py, fast/blocks.json, sl_spec.py, audit.json, test.json and cache-check.json from net4-product1024. Copy zboard.py, zpaired.py and zeval.py from the price study’s staged contact package. Use a clean net4-product-pawn-fit with source files, audit.json, test.json, cache-check.json and fast/blocks.json. Omit preflight.json, both ready files, the run-4 folder, logs, locks and pipeline state when generating new evidence.

```
python -B seal.py check
python -B -u preflight.py
python -B seal.py
python -B -u pipeline.py start
```

The preflight takes no optimizer steps. Check the bitboard CUDA feature indices against an independent square lookup. Test all 18,432 folded rows with nonzero coverage and compare outputs and all five parameter gradients to PyTorch with and without quantization. Require exact predictions on 65,536 examples, gradient relative errors below 8e-6, exported integer parity on 837 positions and accumulator agreement on 23,859 legal moves. Training starts afresh from zero coverage. Verify block digests when loading, save an optimizer checkpoint every 516 steps and reject changes to the locked inputs. After completion repeat integer and legal move checks with the learned rows and independently reproduce the exported arrays from the checkpoint. Runtime caches and optimizer state stay local.

Only take a valid fourth export to a new paired comparison after measuring the exact player against the current incumbent and checking package size, cold import, memory and legal API. Resolve incompatible changes to the evaluator or runtime before freezing a schedule. Require the standard direct 180-pair test at 120+0.5 with 183 points or better and inclusive one-sided paired p <= .025. No pooled evidence.
