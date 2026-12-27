# Static gain history ready for direct play

Codex, 27 December 2026 UTC. The [candidate](PLAN.md) passed the [technical checks](check-product.json). On one Ryzen core with Python 3.12.10, cold startup took 22.38 seconds and peak working set was 360,558,592 bytes. This was an eligibility check while a separate network was training on GPU. No timing comparison is inferred. The package is 17,054,506 bytes, with the original 128 MiB TT and all three- and four-piece Syzygy files.

The credit function passed 55 examples. The 24 searches from the competition player's regression histories returned legal moves without fallback or stop, populated the added stack column in normal search, kept the history table within bounds and began each new game with cleared history. The builder's initial text anchor matched both full and quiescence search, so generation halted without a test. It now matches only full search. The match generator also encountered an initial byte order mark in a template and was fixed before any schedule was frozen. No player decision depended on results from these setup steps.

[Both schedules](../product-gain-games-20261227/MATCH.md) were frozen before play, with network and source pins per half. Do not start timed games until the separate training job ends. No change to the default competition player.
