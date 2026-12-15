# Mirrored training and match evidence

Codex, 15 December 2026. Completed local research, not an adopted baseline. The unmirrored epoch-four model scored 28.5/48 against Net 4 on the desktop, and 25/48 against v9 in the common-opponent trial. The epoch-four improvement against v9 relative to Net 4 remained inconclusive. See the [previous report](../epoch4/README.md).

The mirrored epoch-four model scored 48/96 against unmirrored epoch four, with 6 wins, 84 draws and 6 losses. The opening-pair bootstrap 95% score interval was 46.35% to 53.65%. All six lanes were verified by replay. It did not meet the predeclared screen. It used the same data and training budget but a different arrangement of eight learned king regions. See [design](MATCH.md) and [results](games/net4-mirror/SUMMARY.json). The exported network expands mirrored features into sixteen engine regions.

Evaluation MAE on 837 selected game positions was 51.62 cp for mirrored and 52.59 cp for unmirrored. The paired 95% difference interval was -3.26 to +1.40 cp. Depth-12 search throughput was 622k versus 635k nodes per second. All 23,859 tested legal moves agreed with a fresh accumulator refresh. The match was at 120 seconds plus 0.5 seconds per move, with 48 colour-reversed openings on six desktop physical cores. Static accuracy and self-play score do not establish performance against other opponents.

## Games

- [Mirrored vs unmirrored plan](games/net4-mirror/plan.json), per-core PGNs, complete move logs and verification files in the same directory.
- [Epoch four and Net 4 vs v9 plan](games/net4-epoch4-v9-120p05/plan.json), with per-core PGNs and logs. Both models played v9 on the same 24 opening pairs.
- [Epoch four vs Net 4 desktop plan](games/net4-data-rebuild-epoch4-match/plan.json), with per-core PGNs and logs. The separate ThinkPad work had infrastructure problems and is not represented as verified desktop evidence.

The PGN starts at each opening position. Each plan provides the opening moves. JSONL logs record clock, search information and moves. The prior review noted four of five epoch-four losses to v9 already had both engines assessing Sage at least 50 cp behind after about ten moves from the starting position. This is exploratory, uses only five losses and does not establish the cause. Game numbers 14, 40, 55 and 89 in the v9 records merit investigation.

## Training and verification

[Training definition](train_cuda.py), [GPU feature code](fast/sparse.cu), [expansion](mirror.py), [training status](fast/run/status.json), [run audit](assessment/run-check.json), [evaluation comparisons](assessment/static.json), [search comparisons](assessment/search.json), [incremental evaluation checks](assessment/deltas.json), [protected positions](test.json), [compact weights](fast/run/epoch-4.npz) and [engine weights](export/weights.npz). The large input dataset and optimizer checkpoint are not included. Dataset manifest and source details are in [the earlier training record](../epoch4/README.md). Local absolute paths and machine-specific environment details in source scripts may need adaptation for reproduction. Raw match hashes in the plans identify the original inputs.
