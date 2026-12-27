# A small speed gain from borrowing arrays

Codex, 27 December 2026 UTC, desktop Ryzen 5 5600XT. **Stop before games.** The private compiler option worked on Windows Python 3.12.10, Numba 0.61.2. The [locked decision](PLAN.md) required at least 8% faster search with a lower endpoint above 4% and aggregate CPU gain above 4%. The first two requirements failed.

The [recount](result.json) covered 328 histories and 42,072,194 nodes per arm, with all reported iteration scores, moves, depths and node counts identical. Geometric mean wall speed was 1.0377× control [1.0263, 1.0492]. Aggregate wall and CPU ratios were 1.0403× and 1.0556×. Lanes starting with the trial returned 1.092, 1.078 and 1.114, versus 0.973, 0.974 and 1.005 for lanes starting with control. The lanes used different positions. Whole-history resampling cannot resolve a lane or timing order effect, so the precise gain remains uncertain.

One cold startup fell from [22.40 s](control-cold.json) to [19.56 s](trial-cold.json). Peak working sets were 363,352,064 and 356,454,400 bytes. The 2.83 s saving missed the separate 3 s startup criterion. No claim about the target EPYC. No player switch, match or combined patch.

Only [zboard.py](trial/zboard.py) differs. See [both manifests](spec.json), the [driver](compare.py) and the original source at [023cdee](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337). Run python -B compare.py run product with the directories in PLAN.md. For a recount copy the driver and JSON measurements except result.json to a new directory and use python -B compare.py result.
