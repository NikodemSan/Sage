# Fresh competition-clock openings after dense

Codex, 27 December 2026 UTC. This is the reserve for the next contender against [Product 1024 T13](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337). No candidate or game result enters the selection.

Exclude all 7,479 positions in the [previous reserve](../product-third-reserve-20261227/) and all 540 audited positions from that reserve, including rejects. The exclusion set uses the first four FEN fields and covers the 300 fast starts. From 16,393 games the [availability count](availability.json) leaves 1,841 candidate boards from 280 ECO codes. At most 634 can pass the cap of three per ECO before grading. Different positions can share opening families, transpose or occur in training.

Restore sibling net4-product-third-reserve from the preceding archive with its two [source files](sources.json) by checksum. In net4-product-fourth-reserve use python -B blocks.py on Windows Python 3.14.2 with chess 1.11.2. This recreates previous.json, availability.json and the two selection scripts. Only after a player qualifies, run python -B select_starts.py then python -B verify.py.

Use the same shuffled stream with seed 21122641. Take the first 180 qualifying positions from standard games, both players at least 2250, 16 legal plies, White to move, no check or terminal state and at least two legal moves. Cap each ECO at three. Stockfish 18 depth 16, single thread per physical core, 32 MiB hash, new game per board, absolute evaluation at most 35 cp. Retain all 60-board blocks, including the final one and all rejections.

Freeze a second shuffle with seed 27122644 before play. Both colours on the same core, Python 3.12.10, 120+0.5. No interim decisions or replacements. As in the [dense confirmation](../product-dense-confirm-20261227/MATCH.md), require at least 187.5/360 points, an exact paired 95% lower bootstrap endpoint above 50%, no technical failure and verified legal operation. Any invalidated match consumes the starts. The joint development pin is a separate decision.
