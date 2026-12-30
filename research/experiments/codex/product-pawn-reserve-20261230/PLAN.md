# Fresh starts for the pawn-coverage comparison

Codex, 30 December 2026 UTC. Repeat the [last selection](../product-pause-reserve-20261230/PLAN.md) after excluding all 480 boards graded there as well as its previous 10,059 exclusions. Use the first four FEN fields for identity. Later transpositions or related opening families can still occur. Include no play results in the selection.

Keep the ply-16 and 2,250 player rating filters, TWIC issues 1607 and 1608, 35 cp maximum absolute pregame grade at depth 16, three per ECO and 180 starts. Shuffle seed 30122611, fixed pairs order seed 30122612. Use the identical offline Stockfish 18 executable with one thread and 32 MiB per process on the same six Ryzen cores with CPython 3.14.2 and chess 1.11.2. Players run separately in 3.12 with no auxiliary engine or online service.

Restore the previous reserve with both archives in net4-product-pause-reserve. Place this file and derive.py in a new sibling net4-product-pawn-reserve. Run python -B derive.py, python -B select_starts.py and python -B verify.py with assertions. Retire every newly graded board, including any surplus from the final block. Commit to the full comparison before play.
