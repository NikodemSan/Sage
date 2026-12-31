# How Sage thinks: one move from start to finish

This page needs no programming knowledge. It follows one real move.

[Back to the index](README.md)

## The question

The game has gone 1.e4 e5 2.Nf3. It is Black's turn, and Sage is Black with two
minutes on the clock. Sage receives only two things:

1. The position, written as one line of text called a [FEN](glossary.md#fen):
   `rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2`
2. The time left: 120000 milliseconds.

It must answer with one move.

The numbers below come from one run on an Apple laptop on 31 December 2026. On
another computer the move, depth and timing can differ. It is an illustration,
not a speed or strength measurement.

```mermaid
flowchart TD
    A[Position and clock] --> B{Under 0.1 s left?}
    B -- yes --> C[Play the first legal move]
    B -- no --> D{3 or 4 pieces left?}
    D -- yes --> E[Look the answer up in tablebases]
    D -- no --> F[Decide how long to think]
    F --> G[Search one move deeper]
    G --> H{Enough time spent?}
    H -- no --> G
    H -- yes --> I[Play the best move found]
```

## Step 1: easy cases

If less than a tenth of a second remains, Sage plays any legal move at once. If
there are only three or four pieces on the board (kings included) and nobody can
castle, it looks the best move up in stored [tablebases](glossary.md#tablebase).
Neither applies here.

## Step 2: how long to think

Sage sets two limits ([details](time-management.md)):

- a **target** of about 4.2 seconds: its share of the clock plus most of the
  half second it gets back each move;
- a **hard limit** of about 16.8 seconds that it must not pass.

## Step 3: look one move deep, then two, then three

Sage does not jump straight to a long calculation. It first asks "what is best if
I look one [ply](glossary.md#ply) ahead?" (one ply is one move by one side). Then
it repeats with two, three and so on. This is
[iterative deepening](glossary.md#iterative-deepening). Each round is quick to
redo because Sage remembers what it learned in the previous one, and if time runs
out it already has an answer.

Here is what it thought as it went. The score is in
[centipawns](glossary.md#centipawn) (100 is about one pawn) from Black's side, so
a negative number means Black thinks it is slightly worse.

| Depth | Move it preferred | Score | Positions looked at so far |
| ---: | --- | ---: | ---: |
| 1 | d6 | +11 | 37 |
| 2 to 4 | d5 | +4 to -23 | 282 |
| 5 | d6 | -46 | 605 |
| 6 | Nc6 | -73 | 1,396 |
| 10 | Nc6 | -29 | 9,566 |
| 13 | Nf6 | -47 | 77,240 |
| 14 | Nc6 | -22 | 128,760 |
| 18 | Nc6 | -45 | 624,364 |
| 22 | Nc6 | -33 | 2,477,864 |

Notice that it changed its mind several times early on, and once more at depth 13.

## Step 4: inside one round

In each round Sage does what a player does, only very literally:

1. **Try a move.** For example 2...Nc6.
2. **Try the opponent's replies**, then its own replies to those, down to the
   current depth.
3. **Assume both sides play their best.** White picks what is worst for Black.
4. **Finish the captures.** It tries not to judge a position halfway through an
   exchange. At the end of the line it keeps looking at captures until things are
   quiet ([quiescence](glossary.md#quiescence-search)).
5. **Judge the quiet position** ([the evaluation](evaluation.md)).

Two habits make this fast enough:

- **Stop when the point is proven.** If one reply already shows a move is worse
  than another move Sage has, there is no need to find an even better reply
  ([alpha-beta](glossary.md#alpha-beta)).
- **Skim the unpromising.** Likely moves are tried first and in full. Unlikely
  ones get a shallower look, or none. This is a gamble that usually pays. The
  many rules for it are listed in [Search](search.md).

## Step 5: judging a position

A position is scored in three layers:

1. Count the material and where the pieces stand.
2. Let a neural network correct that count. It has learned from a very large
   number of positions which pieces are well or badly placed, taking into account
   where the kings are and which pieces are attacked or defended.
3. Apply a few hand-written adjustments, for example fading the score as the
   [fifty-move rule](glossary.md#fifty-move-rule) approaches.

## Step 6: stop and answer

After each round Sage asks whether to start another. A best move that has not
changed for several rounds, and that took most of the effort, lets it stop early.
Here Nc6 had been the choice since depth 14, so it stopped after about **1.6
seconds**, well inside the 4.2 second target.

**Answer: `b8c6`** (the knight from b8 to c6, 2...Nc6).

The line it expected to follow was 2...Nc6 3.Bb5 Nd4 4.Nxd4 exd4 5.d3 c6 6.Ba4
Nf6 7.c4 Be7 8.Nd2. This is called the
[principal variation](glossary.md#principal-variation). It is what Sage expects,
not a promise.

## Step 7: remember

Sage notes the position after its move, so it can spot if the game starts
repeating. It also keeps what it learned about which moves tend to work, for the
next move.
