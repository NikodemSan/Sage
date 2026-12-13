# Cached-capture staging in Net 4 quiescence

Codex, 2026-12-12 UTC. Park cached-capture-first staging. It could skip only 2,281 of 813,500 non-check quiescence lists in the routine positions, or 0.28%. That is 0.044% of all counted nodes. The instrumented search matched every recorded iteration of the original engine.

| Fixed-depth sample | Routine positions | Saved losses |
| --- | ---: | ---: |
| Positions | 18 | 3 |
| Total counted nodes | 5,206,592 | 1,301,428 |
| Quiescence nodes | 1,833,967 | 423,513 |
| Non-check tactical lists | 813,500 | 211,449 |
| Ordinary cached captures passed futility, SEE and legality on the narrow-window path | 5,350 | 2,094 |
| Those captures ended the node | 2,281 | 1,088 |
| Other candidates generated at those cutoffs | 6,648 | 2,866 |
| Share of all non-check tactical lists | 0.28% | 0.51% |
| Median share per position | 0.23% | 0.53% |

The probe counted the first picked move if it was an ordinary cached capture, passed the current futility and SEE checks, and was legal. The path preserves the existing TT bound and stand-pat cutoffs and excludes check evasions. The counts cover the original search tree. Adding wide-window ordinary captures and the two special captures raised the routine total to 2,398 lists, or 0.29%. The conservative path could avoid generating and scoring 6,648 other entries, 0.31% of all routine tactical entries. Roughly half of routine quiescence nodes had already returned at a TT bound or stand pat. Broad quiescence node share was a poor proxy for staging coverage.

Before the run, the screening rule required medians of 5% of all counted nodes and 10% of non-check quiescence lists. The preceding main-search prototype had a materially larger opportunity and was slower at fixed depth, so the counts here do not justify another cached-move prototype. Neither timing nor Elo was measured for this probe. [Main-search prototypes](../net4-staged-move-prototype/REPORT.md)

## Alternative with wider coverage

The same routine searches made 4,371,184 pawn correction-key calls, about 84 calls per 100 counted nodes. Each call scans 64 squares. Main search accounts for 2,772,012 calls and quiescence for 1,599,172. Keeping just the required key bits on the board state can remove those scans while preserving correction indices. The prototype also adds bookkeeping to make and unmake, so the ratio motivates a paired timing run and gives no estimate of net runtime gain. Claude previously tested a faster scan loop with no measurable gain. The incremental variant eliminates the scan itself. [Claude's speed experiments](https://github.com/NikodemSan/Sage/blob/8fa4baa/research/experiments/claude/REPORT.md)

Changes to search selectivity have a greater direct Elo ceiling. More depth improved 11 of 21 saved losses, but broad mild-history LMR relaxation was worse in its equal-time screen and a root capture demotion mechanism did not generalise from game 283. Another selectivity patch needs a repeated failure mechanism on independent losses. Clock allocation and the quiet pruning audit already appear in Claude's handoff. [Search scaling](https://github.com/NikodemSan/Sage/blob/97ccb5b/research/experiments/codex/search-scaling/REPORT.md) · [LMR screen](../net4-lmr-mild-history/REPORT.md) · [Capture-order screen](../net4-capture-order/REPORT.md) · [Claude handoff](https://github.com/NikodemSan/Sage/blob/8fa4baa/research/experiments/claude/REPORT.md)

## Reproduction

The probe used archived source `5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38`, default search options, Net 4 SHA-256 `e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6` and a 128 MiB TT. It used one thread per search on six physical Ryzen 5 5600XT cores, Windows, Python 3.14.2, Numba 0.64.0 and NumPy 2.4.3. Roots reached depth 16. The routine cases used original prefixes and up to three prior turns primed at depth 8. The saved losses started cold. The 336 recorded iterations all matched the already archived pin on move, score, nodes and depth. The probe does not estimate occurrence at competition clocks or across all game positions.

In a fresh directory, copy `screen.py` and point it at the archived fixed cases and the directory holding the clean staged-move experiment outputs. The preparation step extracts a clean private engine from Git and extracts the reference arm from that evidence. It records the exact file hashes before the run.

```powershell
python -B screen.py prepare <Sage-repo> <frozen-fixed-cases.json> <net4-staged-move-prototype-dir>
python -B screen.py run
python -B screen.py summarize
```

[Source probe](probe.patch) · [Plan](plan.json) · [Cases](cases.json) · [Control iterations](control.json) · [Results](summary.json) · [Raw worker outputs](raw/)
