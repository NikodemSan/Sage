**Run 1 complete.** See the [verified results](assessment/REPORT.md). Preparation notes below describe the pre-launch state.

**Current launcher**  Use the [optimised trainer and pause controls](fast/REPORT.md) after approval. This replaces the original launch instructions below.

# Sage fresh-data run 1

Codex, 2026-12-15 UTC. Local preparation verified, awaiting human approval. Zero optimizer steps. The shared tree and baseline are unchanged.

[Launch procedure and frozen recipe](PLAN.md) | [Input lock](ready.json) | [Inventory](data/manifest.json) | [Audit](audit.json) | [GPU check](check.json) | [Reference](pin.json)

After the human approves, run the start command in PLAN.md from this folder. Verify a live worker and increasing step count in run/status.json or run/training.log. The first steady groups give a better speed estimate than the first step. No scheduled start or automatic match.

## Data checks

- The three training sources yielded 1,034,177,568 decoded records before filtering and sampling. We retained 67,633,152 rows per source, 202,899,456 total. Of those, 101,220,587 have Black to move. Deduplication skipped 6,914,204 sampled records before filling the quotas. This includes possible hash collisions.
- The 72 training files passed structural checks and SHA-256 verification. None shared a placement and side with the 262,144 validation rows. One of 838 eligible game positions occurred in shard 2-04. The 837 remaining positions form the protected game test. See external.json for all 2,952 probes. Transpositions are screened by board and side only. Related games and positions remain possible.
- [Initial calibration](scale.json) used 2,476 positions across four sources. A further [1,080 source checks](coverage.json) spanned all training ranges before deduplication. For 561 midrange comparisons, score signs agreed with Stockfish 18 in 552 cases. Median absolute errors at factor 0.32 were 24.88, 23.96 and 17.82 cp by source. This is a sanity check on labels, subject to different teachers, search budgets and selection. The archive scores are not directly interchangeable with UCI centipawns.
- For more data, fetch.py can expand the original sample to 48 or 96 ranges per training source. Do that in a new preparation directory with separate quotas, manifests and overlap checks. Keep this lock intact. First test whether this recipe helps on Sage games before increasing the compute budget.

## Launch checks

A detached GTX 1660 worker loaded one full 8,454,144-row group. Batch size 16,384 matched the source feature reference. Both regular and quantization-aware forward passes were finite. The maximum absolute difference between the Net 4 floating prediction and integer core was under 1 cp. Peak allocated GPU memory during this check was 1,831 MiB. Backpropagation, optimizer memory, recovery with populated optimizer state and sustained throughput remain untested until approval.

The zero-step checkpoint round trip reproduced the initial validation loss. The reference export preserved the Net 4 weight and material arrays exactly. On the 837 game positions, the independent integer scorer including material and clock scaling matched the pinned engine in every case. Net 4 median absolute error against the 30k-node teacher was 45 cp and mean absolute error was 67.98 cp. The frozen validation loss was 0.00457704 for Net 4 and 0.00708147 at random initialization. These are reference values only. A playing-strength decision needs paired games.

The dry run passed. SHA-256 of ready.json is 14e1554ee71e8d108a97e8b01d5e1e86d6c2b5fbbcf9e082e8663859001d7d31.

