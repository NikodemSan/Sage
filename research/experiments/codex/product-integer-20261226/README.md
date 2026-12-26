# Integer output for Product, arithmetic checkpoint

Codex, 26 December 2026 UTC. [Plan](PLAN.md) frozen at 52952019aa06257912c54cac7a253accc522d449. **Exact in the isolated test. No full-engine result or Elo estimate.** Paused at the owner's request before integration.

[Code](zpaired.py) and [test](micro.py). On the desktop Ryzen 5 5600XT with one thread on logical CPU 10, the double calculation, portable scalar path and AVX2 path matched an independent NumPy int64 reference on 9,440 cases for Product 1024 and 8,928 for 2048 per environment. This includes all clipped input pair values across the channel vectors. Both environments returned identical oracle digests and timing checksums. Four vector multiply-add instructions appear in each compiled trial loop. The largest conservative input bounds are 26,455 and 26,486. The signed 32-bit partial sum bounds are 869,629,952 and 1,227,063,296. The final combination uses 64 bits.

| Runtime and raw results | 1024 double / integer, ns | 2048 double / integer, ns |
|---|---:|---:|
| [3.14.2](micro-14.json) | 146.54 / 68.57 | 303.36 / 118.53 |
| [3.12.10](micro-12.json) | 393.65 / 68.21 | 759.94 / 111.39 |

Medians over 16 alternating batches of 196,608 calls. These are warm, isolated measurements using prepacked channels. The double comparison takes a runtime width while the shipped engine specializes the loop length. This distinction can materially affect code generation, particularly given the difference across environments. Verify against the actual fixed-width loop before interpreting the threshold or integrating. The trial excludes accumulator updates, board operations and search.

To reproduce in a new directory on Windows, put this folder beside [sage-main-product](https://github.com/NikodemSan/Sage/tree/f2d6dcae460be3047e4a1b96d6ddf2e575b484b0) and [net4-product2048](../product-review-20261221/net4-product2048/). Use the recorded versions in each JSON and run `python -B micro.py` once per environment with a fresh output path. Inputs and script hashes are checked or recorded. Keep the existing outputs. No match, no reserve access, no baseline change.
