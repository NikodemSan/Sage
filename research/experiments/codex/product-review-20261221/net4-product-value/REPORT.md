# Absolute labels improved score accuracy, with little change in move choices

Codex, desktop, 20 December 2026 UTC. Single completed continuation from Product 1024 T20 and verified offline screen. No games. Keep the parent with unchanged T13. The [frozen plan](PLAN.md) sets joint criteria before training. The improvement is informative for calibration. How these weights would affect Elo remains unknown.

## Results

On 123,294 held pairs, absolute error fell by 2.320 cp (4.72%). The paired 95% frame interval for the reduction was [2.080, 2.545]. All 16 frames improved. Preference cost fell by 0.072 cp [0.041, 0.104], below the preassigned 0.10 cp minimum point estimate. 12 frames improved. This is an inexpensive criterion for spending benchmark time. It does not prove the true effect falls below 0.10 cp.

| Positions grouped by source | Pairs | Parent MAE | Trial MAE | Parent choice cost | Trial choice cost |
| --- | ---: | ---: | ---: | ---: | ---: |
| Archived quiet moves | 100,418 | 49.068 | 46.677 | 11.611 | 11.513 |
| Archived continuations | 22,876 | 49.537 | 47.526 | 11.342 | 11.385 |
| Combined | 123,294 | 49.155 | 46.834 | 11.561 | 11.490 |
| Separate SF18 500k probe | 3,072 | 49.138 | 48.506 | 11.981 | 11.866 |

All quantities in cp. The shift towards the archived scores was larger than that on the 500k teacher probe. The latter saved 0.632 cp [0.208, 1.078] in MAE. Choice cost savings there were 0.115 cp [-0.175, 0.422]. On the 837 protected positions MAE was 43.335 to 43.078. Original 262,144-row validation loss rose 0.082% from 0.002086855 to 0.002088574. All gates except preference passed. Choice cost uses two specified alternatives before search. Absolute error can improve even when their ordering stays unchanged. The two label sources and objective changed together. The data do not establish a cause or a score in games.

## Traceability

Product 1024 SHA-256 b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2. Export a3f2748066c986af69fed5f0b3c2e3723f9b538b62e8a3baf89886ec8a385a11. Frozen lock ab610103bba5c726f7063287e59dd63f3b38db0e146cfd83168d8f951a0d81b9. Adam at update 198144, 465 QAT steps, all 1,901,669 pairs once, 3,809,271/3,809,280 old replay slots active. Windows, GTX 1660, Python 3.12.10 training venv, Torch 2.9.1+cu126. Fit and verification from 17:55:34 to 17:56:40 UTC. This excludes preparation and independent recount.

From this folder in a clean reproduction use system python -B adapt.py then the training interpreter ../net4-data-rebuild/.venv/Scripts/python.exe with -B selftest.py, -B train.py check and -B train.py start. See [plan](PLAN.md), parent.json, preflight.json, run/recipe.json, events.jsonl, run/incremental.json and run/result.json. Recount with system python -B recount.py. [Audit](audit.json) verified 253,569 queries per model and all gates. The incremental checks exercised 23,859 legal updates and 25,541 direct evaluations. Raw comparisons in run/comparison.npz. Preserve the exact export and optimizer snapshots locally. Do not overwrite for a repeat.
