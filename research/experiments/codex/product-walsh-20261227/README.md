# Walsh 32 reaches direct play

Codex, 28 December 2026 UTC. [Design and decisions](PLAN.md) · [preflight](PREFLIGHT.md) · [verified exports and row scores](fast/run-4/verified.json) · [package](package/cold-12.json). **Technical checks passed.** Keep Product 1024 T13 in play pending games. No change to the agreed baseline.

## One fit

Windows, Ryzen 5 5600XT, GTX 1660, Python 3.12.10, PyTorch 2.9.1+cu126, CUDA 12.6. Used the sealed [inputs](fast/ready.json) and [commands](PLAN.md) on the original 811,597,824 rows per pass. The planned pause on 27 December left the optimiser at update 116,088 with SHA-256 16cc93a45938f89df3d6ce151a06d73837317279401e976490128794bc15f232. Resumed with python -B -u pipeline.py _worker resume after checking the hashes. Completed 198,144 steps, including the fourth quantisation-aware pass. Only the [fourth export](fast/run-4/epoch-4.npz) can play. Its SHA-256 is c49424b519eb38ec0684218b0d26138c921088128714dee10faf3d837855b840. [All four exports and both compressed logs](fast/run-4/) are retained. The final optimiser hash is in the verification record. The local resumable checkpoint is outside the deployment. The saved eight-unit network was read only.

| Model | Validation loss after four passes | 837 protected positions, MAE in cp |
| --- | ---: | ---: |
| Product 1024 | 0.002086855 | 43.335 |
| [Dense 8](../product-dense-train-20261227/) | 0.001873374 | 42.090 |
| Walsh 32 | 0.001854201 | 42.317 |

Loss improved 1.02% relative to Dense 8. Protected mean absolute error changed by +0.23 cp (group bootstrap 95% interval −2.00 to +2.48), by −1.02 cp (−3.65 to +1.59) against Product. Reproduced both reference score arrays, all 837 deployed outputs, the optimiser and re-export checks and the [23,859 legal increments and 25,541 direct queries](fast/run-4/deltas.json). The [prospective decision](package/audit.json) admits direct games. These are single fits and the offline changes do not establish playing strength.

## Competition proxy

Use net4-product-walsh-fit as above, [the original dense sources](../product-dense-20261226/), net4-product-dense-choices from the [dense package](../product-dense-train-20261227/), the independent [T13 build](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337) as sage-main-product and the pinned history inputs. In a new sibling net4-product-walsh-check with [deploy.py](package/deploy.py), run python -B deploy.py install, python -B package_check.py and python -B deploy.py audit. Restore the recorded cold-12.json and audit.json for hash-based replay of the actual match. Timing varies between runs.

On a single pinned Ryzen logical CPU, cold import took 21.907 s, peak working set was 391,901,184 bytes, peak commit 357,036,032 bytes and all 79 deployed files occupied 17,134,538 bytes. Python 3.12.10, NumPy 2.2.6, Numba 0.61.2, llvmlite 0.44.0 and chess 1.11.2. Checked the AVX2 path, model stride, 128 MiB TT, tablebase probe and ten fixed histories. Host and OS differ from the competition EPYC. Clocked games remain necessary.
