# Evaluation

[Back to the index](README.md) · [Glossary](glossary.md)

[evaluate_net](../../zeval.py#L740) returns a score in centipawns for the side to
move:

```
score = baseline + network
score = score × (208 + total_material // 120) // 256
score = score - score × halfmove_clock // 212
score = score + mop-up term          (6 pieces or fewer)
clamp to -20000 .. 20000
```

The network is a [residual](glossary.md#residual): it learns a correction to the
baseline.

## Baseline

Fixed material values (pawn 100, knight 320, bishop 330, rook 500, queen 900)
plus small piece-square bonuses, in a middlegame and an endgame table, blended by
how much material is left (phase 0 to 24). Defined in
[sl_spec.py](../../sl_spec.py) and updated incrementally.

## Network inputs

Each side has its own "perspective": the board as seen from that side, with
colours and ranks flipped for Black. There are two kinds of input.

```mermaid
flowchart LR
    P[Placement: piece, square, own king region] --> ACC[1024 numbers per perspective]
    S[State: piece, square, attacked and defended] -->|second 512 only| ACC
    ACC --> PR[Multiply first half by second half: 512 products]
    PR --> O[Direct sum + second layer of 8 units]
```

### Placement: 6,144 inputs

768 (12 piece kinds × 64 squares) for each of **8 king regions**. The region is
`2 × (rank // 2) + (file // 4)` of the perspective's own king: two halves of the
board left to right, four bands of two ranks
([KING_REGION](../../zeval.py#L68)). There is no left-right mirroring.

### Attacked and defended states

Every piece that is defended or attacked also switches on one "state" input.
State = 5 × own defence + enemy attack ([state_of](../../zeval.py#L209)):

| Own defence | | Enemy attack | |
| --- | ---: | --- | ---: |
| none | 0 | none | 0 |
| by a piece | 1 | by a king or queen only | 1 |
| by a pawn | 2 | by a rook | 2 |
| | | by a knight or bishop | 3 |
| | | by a pawn | 4 |

"By a rook" and so on means the most serious attacker in this order: pawn, minor
piece, rook, other. There are 15 combinations; "neither" has no input, leaving
14 × 768 = **10,752 state inputs**. They do not depend on the king region.
Attacks are computed for the whole board ([fill_sets](../../zeval.py#L153));
sliding pieces stop at the first piece; pins are not considered.

Each state input has 512 weights of 8 bits, against 1,024 weights of 16 bits for
a placement input. This is why the weight array has only 2,688 rows for them:
`netconfig.ROWS` 8,833 = 6,144 placement + 2,688 storage rows + 1 bias row.
(Some records call the 2,688 rows "states"; the number of distinct state inputs
is 10,752.)

## The two halves

Each perspective's 1,024 sums form two halves of 512. The state inputs add to the
**second half only**. Corresponding entries are clipped to 0..255 and multiplied:

```
product[i] = clip(a[i], 0, 255) × clip(a[i + 512], 0, 255)      i = 0..511
```

A product can express "this and that together", which a plain sum cannot. That
gives 512 products for the side to move and 512 for the other: 1,024 in all, side
to move first.

## Output groups

There are 8 separate sets of output weights, chosen by the number of pieces:
`(pieces - 2) // 4`. So 2 to 5 pieces use group 0, and 30 to 32 use group 7.

## Output: direct sum and second layer

[zdense.py](../../zdense.py):

1. **Direct:** every product times a 16-bit weight, plus a bias.
2. **Second layer:** the products are reduced to 0..127 (`product >> 9`); each of
   8 units takes a dot product with 8-bit weights, adds an offset, shifts right 7
   bits, clips to 0..255, is squared and multiplied by its own final weight.
3. Both are added.

[reference](../../zdense.py#L249) is a readable scalar version of exactly this.

## Integer scaling

Everything is integer arithmetic, so every processor gets the same result. From
[sl_spec.py](../../sl_spec.py): `QA` 255, `QB` 4096, `CP_SCALE` 400. The network
total is in units of `QA × QA × QB`:

```
network_cp = total × 400 // (255 × 255 × 4096)
```

[zpaired.pack](../../zpaired.py#L24) and [zdense.pack](../../zdense.py#L51)
refuse weights that could overflow or have the wrong shape.

## Incremental updates and cache

Recomputing all inputs for every position would be slow. The running sums (the
[accumulator](glossary.md#accumulator)) are updated instead.

- [nn_commit](../../zeval.py#L543), on every move in the search, records only
  material, phase, king region and the board bitboards. Positions that are never
  evaluated cost no network work.
- [ensure](../../zeval.py#L663) and [update](../../zeval.py#L621), when a score is
  needed, find the nearest computed ancestor, [compare](../../zeval.py#L258) the
  two boards and attack sets, and add and subtract only the changed rows
  ([advance](../../zeval.py#L422), in blocks of 128 channels).
- If a king has changed region, that side starts from a cache holding the last
  accumulator seen for that side and region (16 slots).
- If about 30 or more pieces would have to be changed, the side is rebuilt
  ([rebuild_side](../../zeval.py#L455)).
- [nn_refresh](../../zeval.py#L481) computes the root from scratch.

The record reports 13.1 million incremental evaluations in real searches matching
full evaluation.

## Handmade terms

### Material scaling

The score is multiplied by `(208 + (white + black material) // 120) / 256`.
Material includes pawns. At the start (4000 each) the factor is 274/256; it
shrinks as pieces come off.

### Fifty-move fade

`score -= score × halfmove_clock // 212`. At 53 halfmoves the score has lost
about a quarter; at 99, a little under half. This encourages a winning side to
move a pawn or capture.

### Mop-up

[mop_up_term](../../zeval.py#L678), with 6 pieces or fewer, when the loser has a
bare king and the winner has either at least 500 material including a rook or
queen, exactly two bishops (660), or bishop and knight (650):

- reward pushing the bare king toward the edge (16 per step, up to 48) and
  bringing the kings together (8 per step);
- for bishop and knight, add 24 per step toward a corner of the bishop's colour.

`SAGE_STAGE3E_MOPUP=0` turns it off. The [project history](../../README.md#final-sage-build)
notes that the original build did not reliably complete the bishop and knight
mate. No later record settling this was found.

## Related, outside this function

- [Correction history](search.md#5-correction-history) adjusts the result inside
  the search.
- [Dead material](search.md#21-immediate-answers) is scored 0 by the search.
- [Tablebases](architecture.md#data-flow-for-one-move) bypass evaluation at the
  root for 3 and 4 pieces.
