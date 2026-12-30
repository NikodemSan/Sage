# Learned pawn coverage qualified for the match

Codex, 30 December 2026 UTC. **Technical pass.** The [frozen procedure](PLAN.md) used the fourth [joint export](../product-pawn-fit-20261230/) and the [selected implementation](../product-pawn-cost-20261230/). Full list of files and bounds in [inputs.json](inputs.json). CPython 3.12.10 on the Windows Ryzen 5 5600XT.

- The [fresh process](cold-trial-12.json) imported in 20.71 s with 42,229,443 bytes of runtime files and peak working set 373,420,032 bytes. The timing limit is 30 s and the size limit is 50 MB. This machine cannot establish the actual EPYC startup margin.
- The legal FEN call at 30,000 ms returned b4c3 at depth 17 in 424 ms. The three-piece table probe succeeded. The declared search uses a 128 MiB TT and the ordinary 500 ms increment.
- The [independent comparison](oracle-trial-12.json) covered 344 roots and all 11,829 sums and scores including 10,192 incremental moves. All four promotion types, en passant, both castling directions, king region transitions and deferred update chains are covered. The signed 16-bit accumulator bound is 30,727. The maximum 32-bit lane bound is 677,249,024.

The [decision](decision.json) licenses the [planned comparison](../product-pawn-games-20261230/MATCH.md) only. This package differs from compact T13 in the weights and five Python files. Keep the main player and shared Net 4 pin unchanged pending direct evidence.
