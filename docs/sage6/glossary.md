# Glossary

[Back to the index](README.md)

Plain-English meanings, as used in these pages.

### Accumulator
The network's running sums for the current position. Updated when pieces move
instead of being recomputed.

### Alpha-beta
A way of skipping parts of the game tree that cannot change the answer. `alpha` is
what the side to move can already get; `beta` is what the opponent will allow.

### Aspiration window
Searching with a narrow expected score range first, widening if the score falls
outside it.

### AVX2, VNNI, sdot
Processor instructions that do many small sums at once.

### Bitboard
A 64-bit number with one bit per square, marking where something is.

### Capture history
A record of which captures have worked before.

### Centipawn
A hundredth of a pawn. The unit of engine scores.

### Continuation history
How good a move has been as a follow-up to a particular earlier move.

### Correction history
A record of how wrong the evaluation was in similar positions, used to adjust it.

### Countermove
A reply that has refuted a particular opponent move before.

### Cut node
A position where one good move is expected to be enough to stop searching.

### Elo
A rating scale. A difference of 0 means equal; +77 means the stronger side scores
about 61% (in the tested conditions).

### Extension
Searching a move deeper than usual, for example when in check.

### Fail high, fail low
A search result at or above `beta`, or at or below `alpha`.

### FEN
A line of text describing a chess position.

### Fifty-move rule
A draw after fifty moves by each side with no capture or pawn move. The counter of
such half-moves is the "halfmove clock".

### Futility pruning
Skipping a quiet move when the position is so far behind that it cannot help.

### Hash table
See [transposition table](#transposition-table).

### History heuristic
Trying first the moves that have caused cutoffs before.

### Iterative deepening
Searching 1 move deep, then 2, then 3, and so on until time is up.

### Killer move
A quiet move that just refuted another line at the same depth.

### Late move pruning
Skipping quiet moves far down the ordered list.

### Late move reduction (LMR)
Searching later moves less deeply, and re-searching if one surprises.

### Mailbox
A board stored as an array with a border, so off-board moves are easy to detect.

### Mate distance pruning
Not looking for a slower mate when a faster one is already found.

### Mop-up
A hand-written bonus that helps finish off a lone king.

### Multi-cut
Cutting a node because more than one move looks good enough.

### Negamax
Alpha-beta written so each side maximises its own score.

### NNUE
A small neural network designed to be updated cheaply as pieces move.

### Node
One position visited by the search.

### Null move
Pretending to pass. If the position is still good enough, the node can be cut.

### Numba
A tool that compiles Python functions into fast machine code.

### Pair
Two games from the same opening with colours swapped.

### Perspective
The board as seen by one side.

### Ply
One move by one side. "3.Nf3 Nc6" is two plies.

### Pondering
Thinking during the opponent's time. Sage does not.

### Principal variation
The line the engine expects if both sides play their best. A "PV node" lies on a
candidate for it.

### Probcut
Cutting on evidence from a shallower search.

### Quantisation
Storing network weights as integers.

### Quiescence search
Continuing with captures at the end of a line so that positions are judged when
quiet.

### Razoring
Dropping straight to quiescence when the evaluation is very low.

### Residual
A network that learns a correction to a simpler score instead of the whole score.

### Reverse futility pruning
Returning early when the position is already far above `beta`.

### SEE
Static exchange evaluation: working out who wins a series of captures on a square.

### Singular extension
Searching the stored best move deeper when no other move comes close.

### SPSA
A method for tuning many settings at once by playing games with small random
changes.

### Stand pat
In quiescence, choosing not to capture and accepting the current evaluation.

### Syzygy
A widely used tablebase format. WDL files say win, draw or loss; DTZ files help
reach it.

### Tablebase
Stored perfect answers for positions with very few pieces.

### Transposition table
Memory of positions already searched, since different move orders reach the same
position.

### UCI
The text form of a move such as `e2e4`, and the protocol chess programs use to
talk to each other.

### UHO
An opening book of deliberately unbalanced positions, used to get fewer draws in
testing.

### Zobrist hash
A number that identifies a position, updated move by move.
