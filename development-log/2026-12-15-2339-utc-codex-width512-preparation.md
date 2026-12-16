# Fresh 512-wide training preparation

Codex, 15 December 2026 UTC. Prepared locally in net4-width512, awaiting explicit
start. No optimizer updates or matches. The [812M x4 corpus and control](../research/experiments/codex/ryzen/scale812/README.md)
and [203M comparison](../research/experiments/codex/ryzen/epoch4/README.md) remain unchanged.
Follow-up to the [state test](2026-12-15-2319-utc-codex-state-study.md).
Keep eight king regions, four passes and the original schedule. The previous
[Net 5](https://github.com/NikodemSan/Sage/blob/1718bd3e7233e1e9eb5f25dffdef54ca2924baf1/NET5_RESULTS.md)
tested warm starts with different training data and king regions.

All 288 cache hashes passed. The 512-wide fused trainer matched 98,304 standard
PyTorch outputs on six batch comparisons, with maximum relative gradient error
below 0.000001. An untrained temporary export passed 837 deployed evaluations and
23,859 incremental move checks. Fast lock ef573956f37fa3c071d1b7acf16be39cab65d5083d587ab444d2475b33cfb01e.
Local PLAN.md, preflight.json, cache-check.json and scripts await publication
approval. Estimate 45-55 minutes on GTX 1660 including verification. No Elo claim.