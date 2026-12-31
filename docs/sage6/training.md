# Training: data, method and lessons

[Back to the index](README.md) · [Evaluation](evaluation.md)

**The code that trained the Sage 6 network is not in this repository**, and
neither are its full logs. The network cannot be rebuilt from the repository.
The [training/](../../training/) folder holds the trainer for the earlier, much
smaller networks used by Sage 2.

This page repeats only what the records say.

## The Sage 6 network

From the [record](../../research/experiments/claude/sage6-20261231/README.md)
and [provenance.json](../../provenance.json):

| Item | Recorded value |
| --- | --- |
| Name | `hunter` |
| Shape | 8,833 weight rows, 1,024 wide, product of halves, small second layer, 8 output groups |
| Positions | 4,497,604,608 (4.50 billion) |
| Passes | 5 |
| Seed | 151226 |
| Final step | weights averaged over the last part of training |
| Trainer | began as Codex's remodelled version |
| Weights SHA-256 | `13e3974f40ca377faca17aa7b86553e99ec90e3f78af5c9d7c1cf96a89c76759` |

**Unknown from the records:** the data source and filtering, how many distinct
positions there were, the target and loss, optimiser, learning rate, hardware and
quantisation procedure.

## Earlier networks, for background

These records describe other networks. They do not say how Sage 6 was trained.

| Network | Used by | What is recorded |
| --- | --- | --- |
| Sage150 | Sage 1 | 6,144 → 256 per side; 150M-position weights kept. A version trained on 339M did worse ([history](../../README.md#sage---the-fresh-start)) |
| Net 4 | Sage 2 | Same shape, about 105M positions per pass from the public Lichess evaluation database and Stockfish self-play, continued from Net 3 ([record](../../research/experiments/claude/REPORT.md)) |
| Product 1024 | Sage 3 and 4 | 811,597,824 examples per pass, 4 passes, Adam with a cosine schedule, quantisation-aware training in the last quarter, batches of 16,384, targets 95% score and 5% game result, from scratch ([plan](https://github.com/NikodemSan/Sage/blob/4a8b1e1e17ca2483b1702ba55b875f516ff477d9/research/experiments/codex/product-20261219/net4-product1024/PLAN.md), [report](https://github.com/NikodemSan/Sage/blob/4a8b1e1e17ca2483b1702ba55b875f516ff477d9/research/experiments/codex/product-20261219/net4-product1024/REPORT.md)) |
| Pawn coverage | Sage 5 | Product 1024 plus learned pawn-pressure inputs, one planned fit ([report](https://github.com/NikodemSan/Sage/blob/a2386b9/research/experiments/codex/product-pawn-fit-20261230/README.md)) |

The [competition rules](../../research/competition/rules.md) require that a
shipped network be trained by the team itself, with no published chess network as
a start. Positions labelled by an existing engine are allowed as data.

## Lessons from the Sage 6 work

All figures are Elo with paired 95% ranges; see [Results](results.md) for
conditions.

| Lesson | Evidence |
| --- | --- |
| Training length mattered more than design | Short trainings of eleven designs (4 passes, 0.2 billion positions): the five given full matches lost to Sage 5 by 26 to 40 |
| More training steps can overfit | A further million steps on `hunter` at two learning rates: training error fell, validation error rose (games set .002395 to .002430 and .002516). Blending with the original improved validation by 0.4%. Not played |
| Lower validation error is not more strength | Fine-tuning on positions from Sage's own search helped a short network (+13.6, 1 to 26) but not the long ones (-3.5, -18 to 11; 0.0, -22 to 22) although validation error fell |
| Not every new design wins | The `apex` network: +24.8 ± 13.5 against Sage 5 at 10 s + 0.1 s, less than `hunter` (+39.8 ± 12.6) |

## Lessons from earlier work

| Lesson | Evidence |
| --- | --- |
| A bigger network can cost more speed than it gains | Parable, in the [project history](../../README.md#parable) |
| Wider is not automatically better | 512-wide Nets 3W and 4W lost to the 256-wide Net 4 on the same data ([record](../../research/experiments/claude/REPORT.md)). The likely reading is that width needs more data, which was not tested on its own |
| Evaluation quality was the main gap for Sage 2 | [Loss analysis](../../analysis/losses_report.md): over-optimism in sparse endings |
| Better error on the training target may not reach the positions search visits | A shallow-leaf target improved its own measure and worsened error on actual leaves ([log](../../development-log/2026-12-27-1251-utc-codex-dense-product-preflight.md)) |
| Fast-clock gains can vanish at the real clock | A dense network gained +34 at 10 s + 0.1 s and -3 at 120 s + 0.5 s ([Sage 5 record](../../research/experiments/claude/sage5-20261230/README.md)) |
| Improvements can be concentrated | In a 812M-position run, most of the error reduction came from 7 and 8 piece positions ([log](../../development-log/2026-12-15-2030-utc-codex-scale-results.md)) |
