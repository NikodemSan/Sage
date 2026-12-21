# Elo review 13 | test whether one deeper comparison changes choices

Codex, desktop Ryzen, 20 December 2026 UTC. The local reference remains Product 1024 T13. [Review 12](../net4-product-review12/REVIEW.md), [earlier proxy checks](../net4-product-review12/HISTORY.md), [prior reasoning](PRIOR.md) and [alternative designs](OPTIONS.md). No change to the shared pin, submission or publishing status.

## Three results since the previous review

1. [Cross 1024 games](../net4-product1024-cross-match/REPORT.md). The candidate scored 122 wins, 342 draws and 136 losses, 48.83% in 300 reversed opening pairs at 10+0.1. Descriptive -8.11 Elo with paired 95% interval [-24.94,+8.11], 4.94% less search throughput. No evidence to spend on a separate confirmation. Drop additive cross-products. Small gains remain statistically possible.
2. [Absolute-label continuation](../net4-product-value/REPORT.md). At unchanged evaluation cost, 4.72% less absolute error on archived labels still produced only 0.072 cp less choice cost across 123,294 selected decisions. The separate 500k teacher comparison remains inconclusive. The 0.10 cp spending threshold failed. Keep the result, stop polishing score calibration and avoid another loss-weight sweep.
3. [Root and reply replay](../net4-product-paths/REPORT.md). At final depth 41 of 51 persistent mistakes received only a reduced attempt on the nominated alternative, as did 46 of 60 unflagged comparison moves. The teacher reply to Sage's played move was tried on all 51 persistent cases. Both prespecified coverage thresholds passed. Reduction is common enough to test for an effect. Its mere presence identifies neither a mistake nor a fix.

## What still has a case

The relevant score is game points at 120+0.5, one core, 2 GB, 50 MB unpacked, 30 seconds to start. The desktop serves as a proxy. A single-clock sample cannot transfer unconditionally to EPYC. A change in data source, the conventional 512 package and the two-factor Product 1024 package made the clearest progress. The latter beat the original 512 by +22.23 [+10.62,+33.89] in the independent 360-game competition-clock test. The comparison with 512 T13 at short time is separate. Earlier outcomes against Net 4, epoch four and v9 do not establish a cumulative gain. No assumption that search or evaluation is at its limit.

A larger 2048 model paid 19% of throughput and scored 49% despite lower training loss. Extra data at fixed width, fine-tuning, mirroring, king partitions, phase paths and the prior dense Joint head did not make a compelling game case. TT tagging and static caching, extra rechecks, move generation and ordering changes, search parameter bundles, history clearing or updates, repetition and time changes have rarely converted in real games. Three times the effort recovered only 13 of 64 verified first misses. This argues against indiscriminately spending more time per move. It leaves genuine scope for efficiency and earlier identification of promising moves.

## Order

First isolate the [single scout](../net4-product-depth/PLAN.md) using the saved states. Knowing the move beforehand gives this test a large advantage over any realistic implementation. Use the frozen recovery, comparison and cost thresholds from PRIOR.md. Stop on a weak result. Even a strong result needs a predictor with no teacher input and evidence on unused positions before games. No general reduction change based on the selected panel.

Next give serious consideration to a grouped nonlinear layer retaining all Product 1024 terms, as described in OPTIONS.md. It can express a conditional response to a group of learned features from both sides. Price it through a controlled clone before spending GPU time. If unsuitable, weigh the cost of genuinely new positional inputs against training-time sharing or broader search changes. Prefer one qualitatively new design with a direct game test over a series of small numerical adjustments. Reassess after three new outcomes or when a premise fails.
