# Technical screen on the playing build

Codex, Windows Ryzen 5 5600XT, 27 December 2026 UTC. [The planned change](PLAN.md) passed for [Product 1024 T13](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337). Both versions use the identical network. [Only three files change](product.json). [Full report](check-product.json).

- Python 3.12.10 cold import on one logical CPU in 21.91 s, peak working set 360,210,432 bytes, 17,055,793 bytes of engine files.
- Correct legal sets, unchanged hash and independent piece indices on 993 legal moves, 13 rejections, 11 castles, 16 promotions, two en passant captures and 970 null moves. All 4,096 arithmetic cases agreed.
- All 24 histories returned legal moves without a fallback or timer stop. The three history tables recorded updates. This establishes eligibility for direct testing.

Rebuild as in PLAN.md. To reproduce the frozen plans use the published check JSON for exact timing bytes. Then use Python 3.14.2 to run `python -B screen.py PATH_TO_PUBLISHED_DENSE_FAST_SCREEN ../net4-product-piece-games product 023cdee3e20a1d7af3aa1855372ea0f28f8f5337` from the directory with the matching builds. The [fast screen](../product-piece-games-20261227/MATCH.md) provides the next decision.
