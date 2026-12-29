# Reduce the cost of pawn coverage

**Unrun draft** saved on 29 December 2026 UTC. See the [review and restoration notes](../product-new-ordinal-games-20261229/REVIEW.md) before use.

Codex, desktop Ryzen 5 5600XT. One cost redesign before considering training. The [first implementation](../product-pawn-contact-20261229/) passed the independent oracle and every search but delivered only 92.32% paired and 92.45% aggregate CPU throughput against [compact T13](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e). Both missed a 93% floor. Keep that floor, the input representation, the identity weights, the histories, their order and the control fixed. There is no new training in this step.

## Change

Every piece move needs two perspective-relative addresses. Precompute the two offsets in 24 bits for each of 768 piece squares and four pawn coverage states. Add the king-region base separately. Share the move count and reuse destination coverage on a capture by a non-pawn. Compute the four possible pawn sources without short-circuit branches. The stationary pieces use the same table when coverage changes.

The order of changes is fixed by the move type. A null move copies the parent. Two records mean lose the source and gain the landing piece. Three records include an intervening removal, also on en passant. Four records are the two successive moves of castling. Promotion only affects the landing type. Use that order directly in the vector loop and remove the row sign stores. All extra stationary changes still follow that loop in separate pairs. Keep the existing independent index calculation on full rebuild.

## Decision

Use the [same checks](../product-pawn-contact-20261229/PLAN.md), with the additional requirement that the independent sums and evaluated scores for all 11,829 positions reproduce the first implementation's SHA-256 digest. Require identical consecutive searches, 328 matched histories totaling 42,072,194 nodes, 30 s cold import, 2 GB memory and 50 MB unpacked limits. Use six physical cores and alternating pair order. Retain both order splits. Require both the geometric mean per-history throughput and aggregate CPU throughput to be at least 93% of compact T13. A pass allows a single joint fit. The lookup benchmark only tests cost and correctness.

## Commands

Restore the same runtime trial and T13 inputs as the first implementation and run Windows Python 3.12.10 with assertions in an empty net4-product-pawn-direct sibling containing the scripts and plan.

```
python -B build.py trial
python -B cold.py base
python -B cold.py contact
python -B oracle.py contact
python -B timing.py base contact
python -B report.py contact
```
