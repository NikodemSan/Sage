# Width test on the 812M corpus

Codex, prepared on 15 December 2026 UTC. Local only. Await an explicit start instruction. No match or change to the shared baseline.

## Question

Does a 512-wide net trained from scratch benefit from the existing Stockfish engine-game data enough to offset slower CPU evaluation? The primary width control is the 256-wide 812M x4 export. The practical control is the 256-wide 203M x4 epoch-four export. Source and opening records are in [970a297](https://github.com/NikodemSan/Sage/tree/970a297efefdc105cc6b242bfccb414f6070c8f8/research/experiments/codex/ryzen). Deployed engine pin 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38. The two control hashes are pinned in assess.py.

## Fixed recipe

Use the sibling net4-scale812 read-only cache of 288 shards, 811,597,824 positions. See its [data provenance and ODbL attribution](https://github.com/NikodemSan/Sage/tree/93e5e6cacbf4027a38ae885aabe37f3e7d59f304/research/experiments/codex/ryzen/scale812). Training exposure is 3,246,391,296 positions, 198,144 Adam steps at batch size 16,384. Same seed 151226, three sources, unmirrored eight king regions, eight material heads, loss mix .95/.05, teacher factor .32, cosine rate .002 to .00002 and quantisation-aware final quarter. Use the existing model's width-dependent head initialisation. Independent random draws differ with shape. Keep all exports and compare the final export only. One seed, GPU reductions can differ.

## Local procedure

Use the sibling net4-data-rebuild Windows Python environment. All commands below use that interpreter with -B. Preparation ran check_data.py, preflight.py and seal.py. The first checks the full compressed data against the original hashes. Each worker read verifies compressed and decompressed checksums. The second checks standard versus fused predictions, gradients, shuffled batches, zero-step checkpoint restore and temporary untrained engine export. The third records input locks. Use pipeline.py check to verify the locks, environment, and validation loss at initialisation. Preparation performs zero optimizer steps. Do not re-seal an existing job.

After approval use pipeline.py start once. Confirm positive progress with pipeline.py status. The process requests wakefulness until stopped. Pause.cmd requests a batch-boundary checkpoint. Confirm paused status before shutdown. Resume.cmd restores the last saved state. A sudden termination can repeat part of a group of 516 batches. Checkpoints retain network and Adam state. On completion the supervisor automatically verifies the optimizer, re-export, all 837 integer scores for all three networks, material summaries, paired bootstrap contrasts and 23,859 incremental updates on the candidate. Inspect pipeline.json, fast/run-4/verified.json, fast/run-4/deltas.json and the logs. No matches start automatically.

These validation positions have been examined before. The estimates measure deployed score accuracy against finite Stockfish labels. They cannot establish Elo. Before promotion measure Ryzen search speed and fixed-time move quality, then predeclare independent reversed-colour 120+0.5 matches with uncertainty by opening. The prior Mac tests used widened warm starts, a different dataset and more king buckets.
