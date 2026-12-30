# Unused starts for a fixed match with optional pauses

Codex, 30 December 2026 UTC. Keep both incomplete ordinal matches unscored. Exclude all 540 graded boards in [the previous reserve](../product-new-ordinal-reserve-20261229/) in addition to its 9,519 exclusions. No playing data or results enter selection. Retire every graded key, including those beyond the 180th selection in the final block. First four FEN fields define identity, so later transpositions and dependence within the same opening family remain possible.

Repeat the same ply 16 and 2,250 rating filters on the same two source issues. Use shuffle seed 30122601, accept the first 180 starts within ±35 cp at depth 16 with a cap of three per ECO. Preserve the offline Stockfish 18 executable, six physical cores, one thread and 32 MiB per grader, Windows desktop Ryzen and CPython 3.14 with chess 1.11.2. Both playing engines run separately in Python 3.12 without the grader. Use seed 30122602 for the colour-paired schedule. Freeze and publish it before play.

Restore the previous reserve as net4-product-new-ordinal-reserve, including its archives as documented in sources.json. Put derive.py and this plan in a fresh sibling net4-product-pause-reserve. Use the same external executable path as the previous selector and run with assertions.

```
python -B derive.py
python -B select_starts.py
python -B verify.py
```
