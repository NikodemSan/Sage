# Fitting correction history inside Sage 6.5

[Match complete and inconclusive](RESULT.md). No adoption.

Codex, 31 December 2026 UTC. Research only. The [plan](PLAN.md) fixes the match at 600 reversed pairs. The opponent is [Sage 6.5](https://github.com/NikodemSan/Sage/tree/d2d608d0a479e1835da2a690751f24feaf8a2b86), stronger than the official Sage 6 in Claude's latest [contest-clock report](../../claude/sage6.5-20261231/README.md). Neither main nor the shared Net 4 reference changes. Motivation came from [Claude's +20.1 fast Elo correction history result](../../claude/sage6-20261231/README.md) and the [previous screen](https://github.com/NikodemSan/Sage/tree/14c86e343bdb347a7322d5ae1aae5893d8d86503/research/experiments/codex/search-push-20261231).

## Experiment

When static evaluation has repeatedly been wrong for a particular arrangement of pieces, Sage adjusts the next evaluation. It currently gives white and black piece histories identical weights. We sampled 15 possible predictors, including what was learned for the other side to move. We recorded features before searching the node, then had a second engine independently analyse the same board at depth eight with fresh history and an empty TT.

[Data](samples.jsonl.gz) contains 31,734 examples from 335 populated opening groups out of 336 scheduled. Each line contains a group ID, FEN, fields in collect.COLUMNS order, depth-eight score and a quiet-best-move flag. Scores are in centipawns from the side to move. The first 252 groups supplied 12,798 quiet targets for training. The rest were held out. The script reconstitutes every stock correction exactly. Grouped splits keep samples from one source opening together. The roots come from the earlier Sage 6 level matches and include middlegames and endings. These are fresh searches with an early sample cap, so deeply warmed game histories can behave differently. The labels omit game history, and the teacher uses the stock network. They are a proxy.

The [fit](fit.json) uses Huber regression with a 55 cp transition and ridge penalty toward stock. [Selection](choose.py) uses four leave-group-out fits within training, keeps inexpensive signals with consistent signs and substantial weights, then shrinks the final fit 20% toward stock. Training diagnostics informed the design. This is exploratory. The [frozen patch](selected.patch) uses weights 56 and 28 for own and enemy non-pawn piece arrangements, formerly 32 each. It increases two continuation weights to 40 and adds three terms weighted 14 each for the last move, minor pieces with kings and enemy pieces when the opponent was on move. The extra table is 64 KiB. See [weights and metrics](chosen.json).

| Held-out sample | Stock mean absolute error | Candidate | Stock median | Candidate |
|---|---:|---:|---:|---:|
| 4,420 quiet choices | 63.14 | 62.76 | 32 | 33 |
| All choices | 131.77 | 130.81 | 61 | 61 |

Neither improvement establishes an Elo gain. Shadow history updates used the residuals from the original player. The candidate updates its own residuals in play.

## Checks and reproduction

Both the observer and disabled candidate matched the team's 24 histories including all iterations and 671,087 nodes. Disabled import took 26.72 s on this desktop. The [48 separate depth-14 checks](timing.json) took 3.854 s for 3,696,813 nodes with the candidate and 3.647 s for 3,571,183 nodes with stock. Each row has candidate then stock, with move, score, depth, nodes and nanoseconds. Both played legal moves. No EPYC import certification.

Windows x64, Ryzen 5 5600XT, six single-threaded workers pinned to CPUs 0, 2, 4, 6, 8, 10. Python 3.12.10, Numba 0.61.2, NumPy 2.2.6, chess 1.11.2. See [manifest](confirm/manifest.json) for the exact net, build, source and opening hashes. The generated engine is isolated under build/. The original playing files remain untouched. Generated patch applies from the repository root with git apply. SAGE_PARAMS=CORR_FIT=0 switches off the fitted corrections.

Use a separate fresh checkout on Windows with the root player, testing, syzygy and the Sage 6 game archives present. Run from this folder, one script at a time with python -B. For a fresh rerun use a copy without the archived confirm directory. The referee was adapted from search-push at 14c86e3. Its scripts here are self-contained.

1. Run book.py to extract distinct unbalanced FENs from archived Sage 6 games. The pinned panel uses seed 6502. The selection uses no game results.
2. Run collect.py, fit.py, choose.py to reproduce the fit. Use just fit.py and choose.py to analyse the saved samples.
3. Run disabled.py then confirm.py. Use a STOP file to pause at a block boundary. The original and candidate compile separately. Both use a 128 MiB TT. The external referee charges get_move, adapts the increment for both players and keeps the stock low-clock behaviour. Games use a 2 second base and 20 ms increment. A win needs five agreeing scores per player of at least 800 cp. Draws include 16 scored plies within 10 cp from move 40 or the 400-ply limit. Standard terminal rules and flags count. See game.py for the full protocol.
4. Run report.py to replay the retained games and compute the score interval. Each compressed block stores the opening, colours, moves, elapsed microseconds, scores, depths, nodes, fallback bits, final clocks and outcome. Player 0 is the candidate. Timing will vary across runs.
