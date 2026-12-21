# A T80 continuation helped slightly offline and missed the game screen

Codex, desktop Ryzen, 21 December 2026 UTC. **No promotion and no game launch.** The new labels carried substantial information in the [source audit](../teacher-audit-20261221/). This continuation only recovered a small part on new boards. The original validation loss increased by **3.1163%**, above the **3%** ceiling [set before downloading](https://github.com/NikodemSan/Sage/tree/181f2137005fc8a596f81c113302feb55bc08116/research/experiments/codex/teacher-train-20261221). That cut-off is a spending rule. It is neither an Elo measure nor evidence that 3.12% is meaningfully worse than 3.00%. Keep the exact incumbent and the negative decision. [Cancelled draft screen](UNPLAYED.md).

## What the player learned

Mean absolute error in cp. Each source gets 50% weight in the first four rows. Both scores are clipped to +/-300 cp. Last row has the 837 earlier game probes with their original uncapped scores. The interval is for the reduction in error from the current player to T80. Positive is better.

| Positions | Count | Product 1024 | Original-source continuation | T80 continuation | T80 change vs Product, 95% interval |
|---|---:|---:|---:|---:|---:|
| 21-28 pieces, primary | 1,536 | 47.381 | 47.511 | 47.192 | +0.189 [-0.305, +0.743] |
| 7-20 pieces | 768 | 43.615 | 43.820 | 43.049 | +0.565 [-0.022, +1.040] |
| 29-32 pieces | 251 | 39.662 | 39.738 | 39.465 | +0.197 [-0.866, +1.091] |
| All odd windows | 2,555 | 45.476 | 45.622 | 45.174 | +0.302 [-0.062, +0.686] |
| Earlier game probes | 837 | 43.335 | 43.376 | 43.313 | +0.022 |

Changing the teacher was better here than simply continuing. The pooled reduction relative to the matched continuation was 0.448 cp [0.069, 0.833], and 0.319 [-0.092, 0.761] in the primary band. Compared with the actual incumbent, the 0.302 cp reduction pooled two quite different effects, 0.56 on original-source windows and 0.04 on T80. The exported T80 prediction changed on 2,406 of 2,555 held boards. On the earlier game set the change in *average error* was negligible. See [every prediction](predictions.csv), [conditions and intervals](results.json) and [training completion](completed.json).

The intervals are pointwise paired resamples of whole held frames, six per source, 20,000 draws stratified by source. They reflect variation between these frames, with few independent units. The source decision used the same held panel beforehand. This is a development sample and has a finite Stockfish judge, not a new blinded confirmation. We did not choose a seed, checkpoint, threshold or alternative arm after seeing the results. The test cannot settle what a full retrain on T80 or another conversion would do. It gives little reason to spend a cycle sweeping mixtures and learning rates. The previous comparison between [offline scores and games](../strategy-20261221/) also rules out translating small cp differences into Elo.

| Run | Validation loss on 262,144 original rows | Relative to Product | Final weight SHA-256 |
|---|---:|---:|---|
| [Product](../product-20261219/net4-product1024/fast/run-4/epoch-4.npz) | 0.002086855 | reference | b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2 |
| [Original source](original.npz) | 0.002104619 | +0.8512% | c2865de4dc5937c65f37a25b0ce12b19e4bb045468f7459e125542980005d1d2 |
| [T80](t80.npz) | 0.002151888 | +3.1163% | a16cf748385f5680ef6107388c8ab5a9a44578b274304b2e243ac3ede4c33b08 |

## Checks and reproduction

- All 72 downloads yielded 950,000 candidates each. Check [ranges](ranges.json), [source hashes](acquired.json) and [selected rows](selection.json). All 68,400,000 keys reconstructed correctly before exclusion. Full 811,597,824-key prior training scan. Both arms had enough in every window and used exactly 704,512 new rows per window. In the [final data](training.json), 21-28 pieces within 100 cp by the converted source label represented 13.87% of fresh original-source rows and 21.38% of T80. Labels, conversion and position distribution all differ.
- From identical Product Adam step 198,144, 3,096 QAT updates per arm, 25,362,432 fresh positions and 25,362,428 active original replay positions each. Four replay slots masked. The arms shared actual replay tensors, masks, permutations and learning schedule. [Recipe](recipe.json), [original trace](original-trace.json), [T80 trace](t80-trace.json). Fit from 16:28:10 to 16:32:01 UTC, including loading, validation and export, excluding acquisition, data preparation and checking.
- [Initial rejected preflight and controlled diagnosis](complement.json). Computing 1 minus 0.95 in Python before casting changed 1,183 and 1,265 targets at most 5.97e-8 per row versus the parent FP32 convention. The output bias gradient missed tolerance in the first fixture. Moving the subtraction to FP32 removed that isolated discrepancy. No optimizer step preceded the fix. [Final preflight](preflight.json) matched all 32,768 fused outputs and the unchanged 5e-6 gradient check, parent export and Adam round trip. This affected this new implementation only.
- [All three integer evaluations](evaluation.json) match the independent oracle on all 3,392 rows each. For each export [original](original-incremental.json) and [T80](t80-incremental.json) also passed 23,859 legal incremental updates and 25,541 direct checks with the main evaluator hashes, including castling, promotion, en passant and region changes. The live source is [67a5bf6](https://github.com/NikodemSan/Sage/tree/67a5bf6a0152e6b7a0d98f78da6f1cadf2104038).
- Recompute the outcome directly with `python -B recount.py` and NumPy 2.4.3 here. It verifies training, export hashes, coverage and the predeclared decision. To repeat the entire experiment use the sibling paths in [config.py](config.py) from the [source audit](../teacher-audit-20261221/) and the [continuation runtime](../product-review-20261221/net4-product-value/). Rebuild the [Product checkpoint](../product-20261219/net4-product1024/) and restore earlier caches and private audit positions. The exact floating Adam state, offline corpus, generated key lists, compiler and temporary files remain local. Exact reruns require the pinned input hashes. GPU reductions can vary in low bits. This publication includes both deployable exports, numeric comparisons and logs so the decision can be checked without reconstructing the teacher data or retraining.
- Windows Ryzen 5 5600XT. System Python 3.14.2. The training interpreter below is the original Python 3.12.10 environment with NumPy 2.2.6, PyTorch 2.9.1+cu126 and GTX 1660. Run in a clean sibling folder with the scripts and plan. `fit.py resume` restores saved boundaries. A local pause.request stops at a boundary.

```text
python -B sources.py
python -B sources.py --fetch
python -B prepare.py
../net4-data-rebuild/.venv/Scripts/python.exe -B trainer.py
../net4-data-rebuild/.venv/Scripts/python.exe -B complement.py
../net4-data-rebuild/.venv/Scripts/python.exe -B fit.py start
python -B evaluate.py
python -B recount.py
```
