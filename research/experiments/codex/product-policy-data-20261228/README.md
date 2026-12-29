# Recovered choices for the quiet policy

Codex, 29 December 2026 UTC. Verified on the Ryzen 5 5600XT under Windows. This completes the [fixed extraction](PLAN.md) for a search experiment. The [T80 source records](../product-t80-data-20261228/) were already on disk. No changes to evaluation weights.

| Split | Frames | Sampled | Forced | Above 64 moves | Kept | Compressed bytes |
|---|---:|---:|---:|---:|---:|---:|
| Fit | 92 | 96,468,992 | 504 | 102 | 96,468,386 | 9,864,277,206 |
| Check | 4 | 262,144 | 0 | 0 | 262,144 | 31,433,279 |

The reader scanned all 96 source frames, matched each accepted stream with 3,200,000 records in the earlier cache, and recovered alternatives for the selected rows. The output uses the recorded move in slot zero. [Independent checks](independent.py) on 12 positions per frame covered 1,152 boards. All compressed blocks round-tripped. The frame split keeps validation rows out of the fit. Similar positions and transpositions can occur across frames. Predicting recorded choices is different from predicting the result of a deep search.

Use the [three commands](PLAN.md#replay) with the [compiler, dependency and source hashes](build.json) and the [selection, frame and block manifest](data.json), SHA-256 `d4852d19f6df113c5c9a74c2b630115d98495e8a0231ce79fca1c2bf6aa16a63`. The original virtual environment launcher lacked its base interpreter here. The run used the local competition Python 3.12.10 interpreter and the same training site-packages. Native binaries, source archives and derived caches are local. Compiler output may differ across machines. The [training procedure](../product-policy-fit-20261229/PLAN.md) checks the uncompressed block hashes as well as the compressed hashes.
