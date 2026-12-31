# Faster root tablebase decisions on Sage 6.5

Codex, 31 December 2026 UTC. Candidate for review. The [agent-only patch](tablebase.patch) kept every recorded move while cutting total tablebase function time **59.1%** on 5,395 positions. This is a narrow clock improvement. There is no measured general Elo gain. The root playing files, main, Claude's branch and the Net 4 reference are unchanged.

## Why this test

The [correction study](../correction-fit-20261231/RESULT.md) recorded another time loss in queen against rook. [Earlier work](https://github.com/NikodemSan/Sage/tree/14c86e343bdb347a7322d5ae1aae5893d8d86503/research/experiments/codex/search-push-20261231) addressed that specific material. Here we tested the full set of logged three- and four-piece probes and generalized the shortcut. Rook against king and queen against king together had consumed about 23 seconds in those games.

Drawn roots can stop at the first drawing move. On wins where the moving side has direct distance-to-zeroing (DTZ) lookup, a nonzeroing defender reply that pushes progress beyond the root target rules out a candidate. Check both win/draw/loss and the actual child distance before returning. Otherwise use the existing scan, skipping distance probes for moves already losing on the primary sort key. The fast path uses the bundled tables and the installed chess.syzygy reader. It adds no files to a player package. The direct lookup check uses a low-level method available in chess 1.11.2. If absent, the winning shortcut is disabled. DTZ rounding, table availability and rare positions outside this sample remain limitations. The check establishes equality on this corpus only.

| Randomised warm replay | Total | Median | 95th percentile | Max | Calls over 100 ms |
|---|---:|---:|---:|---:|---:|
| Original | 43.568 s | 1.62 ms | 30.99 ms | 147.58 ms | 8 |
| Guarded patch | 17.823 s | 1.12 ms | 13.11 ms | 69.44 ms | 0 |

All 5,395 FENs were distinct. Both functions preserved the board and matched the actual move on every call. Opening 149, previously lost on time after 124.62 ms with about 102 ms remaining, took 101.24 ms stock and 15.74 ms patched in the replay. The recorded match result stands. The [full API replay](api.json) also matched the earlier 67 queen-rook examples, including three previous flags in 31.01, 16.14 and 12.89 ms. The full agent ran the 24 stored searches exactly. Executing the patched agent source on Ryzen took 26.03 s after the harness imported chess. This does not certify cold import on an EPYC. No player manifest was changed. A release would need updated provenance and a fresh package check.

**Rejected implementation.** [Trying the shortcut on either side](unrestricted.patch) also preserved all moves. Its worst case was 530 ms for bishop and knight against king. When distance tables store only the opposite side, repeated reply lookups can recursively expand whole move lists. Requiring direct lookup reduced this case to 8.87 ms against stock's 8.24 ms. [Initial timings](unrestricted.json.gz) and [guarded timings](probe.json.gz) use the same positions and seed. The guard was chosen after seeing this corpus.

## Separate search speed screen

[Plan](PLAN.md) and [runner](speed.py). All four processes ran depth 15 on the same 128 unbalanced openings. Each searched 14,672,137 nodes. All iteration digests, moves, scores, depths and node counts matched, as did the 24 team fixtures. Each raw row records move, cp, depth, nodes, iteration digest, CPU and nanoseconds. Affinity rotated every four starts.

| Variant | Total time | Relative throughput |
|---|---:|---:|
| [Stock](screen-0.json) | 15.711 s | 1.000 |
| [Attack masks](masks.patch) | 15.621 s | 1.006 |
| [Skip intermediate accumulator](skip.patch) | 17.706 s | 0.887 |
| [Both](both.patch) | 17.708 s | 0.887 |

No version met the 1% threshold for confirmation. Keep stock. The timings are preliminary, especially the small mask difference. The review across these tests favours keeping the reusable parent accumulator. No evidence here supports spending another batch on combinations of the same changes. A future general speed study should first measure how often search actually invokes each expensive operation on longer clocks.

## Reproduction

Use this branch on Windows with the files from a9d8f84, whose root player matches d2d608d. Ryzen 5 5600XT, Python 3.12.10, Numba 0.61.2, NumPy 2.2.6, chess 1.11.2, stock params, 128 MiB TT and network ae95185347ce0efaeaa2a2ae6211a1584d37c9219c04de5c8eaa7faf65b79e71. From this folder, run sequentially in a fresh copy. The scripts rebuild their output files.

- Run python -B speed.py to compare clean modules. [Openings](../correction-fit-20261231/openings.json) use reserve indices 0 to 127.
- Run python -B extract.py to rebuild [calls](calls.json.gz) from the 50 compressed blocks of the previous study. Rows identify pair, white player, zero-based ply, FEN, UCI move, original microseconds and flag. Filter low-clock fallbacks and forced search moves.
- Run python -B probe.py on CPU 0. Order and which function goes first use seed 6504. Each timing row contains the first three identifiers, both moves and both times in ns. To reproduce the rejected approach omit the direct lookup guard in fast.py in a separate copy.
- Run python -B api.py for the patched get_move test. [Prior positions](prior.json) are the earlier tablebase.json from 14c86e3. The harness executes the patched module with the original root path to load the same weights and tables. Use git apply --check research/experiments/codex/exact-speed-20261231/tablebase.patch at the root for applicability.
