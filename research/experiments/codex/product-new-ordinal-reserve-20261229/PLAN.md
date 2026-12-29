# A clean reserve for the new ordinal test

Codex, 29 December 2026 UTC. The earlier [ordinal fragment](../product-ordinal-games-20261228/interrupted/) remains unscored. Use this panel after the policy match and a separate technical check. No playing decisions or outcomes from either source enter selection.

Reapply [the same rule](../product-policy-reserve-20261229/PLAN.md) to the same two TWIC source archives, using a different shuffle (29122681) and excluding every graded position from the previous comparison. The cumulative exclusion list has 9,519 keys. Use the first four FEN fields and check every game identity. Transpositions later in play remain possible. The source issues are shared. This test does not claim a new opening distribution.

As before, take the first 180 eligible positions at ply 16 with grades within ±35 cp and a cap of three per ECO. Verify the final full grading block even after reaching 180. Record all keys as used. Preserve the existing Python grader, Stockfish 18 executable, sources, CPython 3.14 desktop interpreter with chess 1.11.2, six lanes at one thread each, 32 MiB each and depth 16 offline. The grading engine is external to both players.

Recreate the previous reserve in net4-product-policy-reserve with its public records and the two archives from its sources.json. Place derive.py in a clean sibling net4-product-new-ordinal-reserve. Run the following on Windows with assertions enabled. The executable is referenced at the previous path by the generated selector.

```
python -B derive.py
python -B select_starts.py
python -B verify.py
```

Predeclare the match schedule separately with order seed 29122682. New panels cannot supplement the interrupted test.
