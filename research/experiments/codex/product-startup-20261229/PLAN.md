# Leave time for initialization on the competition clock

**Unrun draft** saved on 29 December 2026 UTC. See the [review and restoration notes](../product-new-ordinal-games-20261229/REVIEW.md) before use.

Codex, desktop Ryzen 5 5600XT. Prospective cost study. [Policy cost](../product-policy-cost-20261229/) reached 29.28 s on one isolated empty-cache import. The [verified compact release](https://github.com/NikodemSan/Sage/blob/001005a306affdb7a8cb5e812d93733856e4b15e/testing/product1024-compact-verification.json) took 23.38 s in isolation and missed 30 s during concurrent data work. The limit in the final is 30 s.

Try two changes separately and together. All compiled functions on the playing path keep their pinned signatures. Python entry points, warmups, clocks, move generation, evaluation, hash tables, tablebases and search remain as before.

- **lean** omits separate C-callable wrappers on fixed signatures and compiles four standalone diagnostic functions only on demand. Check that all four remain unused even after consecutive real searches.
- **views** compiles kernels that only borrow arrays with Numba's private _nrt option off. Keep it on at the Python clock boundary and leave all ordinary decorators alone. This worked on the [original layout](../product-borrowed-20261227/) but saved only 2.83 s in one comparison. The large structured state, integer head and tighter remaining import budget all change the question. Treat this as specific to the tested compiler.
- **both** combines those changes. Keep separate evidence for each. Stop on any technical mismatch.

Use the exact incumbent of the [competition comparison](../product-policy-games-20261229/MATCH.md) or its challenger if that earns promotion. Two isolated empty-cache imports on logical CPU 10 in opposite order. Use the same Windows Python 3.12.10, NumPy 2.2.6, Numba 0.61.2, llvmlite 0.44.0 and chess 1.11.2. Require both imports under 30 s, memory under 2 GB, unpacked files below 50 MB and tablebase and startup checks. Retain late imports. Compare consecutive searches preserving the game state and all 328 reference histories at depth 14. Require every move, score, iteration, statistic and node count to match. Time separately on the six physical cores in alternating order.

Consider a change for the next package if it saves 3 s or at least 15% in mean startup time and retains at least 99% of the control's geometric paired and aggregate CPU throughput. Prefer the simpler passing change in case of negligible differences. End-to-end cold import is noisy. This does not establish an Elo gain, competition host performance or a new baseline.

Restore the [cost study](../product-policy-cost-20261229/PLAN.md) as net4-product-policy-cost, its cold packages, reports and raw timings and the [reference histories](../product-quiet-live-20261225/) as net4-product-quiet-live. Run in a new net4-product-startup sibling with no other work on the machine. Use d6 in place of base only in the first command for the policy player.

```powershell
python -B build.py base
foreach ($tag in 'base','lean','views','both') { python -B cold.py $tag }
foreach ($tag in 'both','views','lean','base') { python -B cold.py $tag again }
foreach ($tag in 'lean','views','both') {
    python -B timing.py base $tag
    python -B report.py $tag
}
```
