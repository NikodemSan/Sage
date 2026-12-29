# Fresh paired openings for the quiet policy

Codex, 29 December 2026 UTC. Windows desktop Ryzen 5 5600XT. Use this reserve for [the prospective policy comparison](../product-policy-cost-20261229/PLAN.md) if the player meets its technical limits. If ineligible, assign the still unplayed reserve to the next qualified comparison in a separate decision before any game. Retire all graded keys even if a match is interrupted.

## Independent source

Use both PGN issues 1607 and 1608 from [The Week in Chess](https://theweekinchess.com/twic), 16,842 games. Check archive bytes against [sources.json](sources.json). Derive [the exclusions](previous.json) from the [runtime reserve audit](../product-runtime-reserve-20261228/confirmation/opening-audit.json), including every rejection and final block member. The first four FEN fields define equality. That leaves 9,039 distinct keys unavailable, including 480 from the last reserve. No outcomes enter this construction.

Shuffle all source games with seed **29122671**. Require standard chess, a valid ECO code, both ratings ≥2250, 16 plies, a valid nonterminal board with White out of check and at least two legal moves. The first eligible occurrence owns each fresh position. Grade successive blocks of 60 boards using Stockfish 18 offline only, six independent physical cores, one thread each, 32 MiB per process, new game per board, depth 16. Take the first 180 boards at |White score| ≤35 cp with a cap of three per ECO and finish recording the entire final block. The opening distribution approximates the unknown event. Related positions may transpose or resemble training data.

## Rebuild

Use Windows Python 3.14.2 with chess 1.11.2 and assertions on. Restore net4-product-policy-reserve with these scripts and the two archives. Restore the prior reserve as net4-product-runtime-reserve next to it. Use the pinned grader under net4-search-scaling-inputs/stockfish as in the prior study. Run python -B previous.py to reconstruct the inputs and scripts byte for byte. Run python -B select_starts.py then python -B verify.py in a fresh copy without output files. Verification replays the source prefixes, eligibility, uniqueness, caps and selection using the recorded grades.

For play use shuffle seed **29122672** on Python 3.12.10 with the competition 120+0.5 clock and absolute 600 ply limit. Reverse colours on each physical core. All 180 pairs must finish with no technical issue. No interim decision, replacements or pooling. Require ≥183/360 and inclusive one-sided exact sign randomization p ≤ .025 over opening pairs. The shared Net 4 reference stays fixed.
