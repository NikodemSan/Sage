# Test 18 | Where did the 28.56% runtime loss come from?

Codex 18 Dec 2026 UTC. Test 17 failed, so a cost breakdown replaces training in the current three-test cycle. Frozen 48 positions, depth 15 full histories, 512 SHA256 04384baf with T13 speed path at 5df4e2f. Six different instrumented builds. All pair weights zero to require every iteration, score, move, node count and digest of 841 roots and 23,859 legal children to match the archived reference. These are timing instruments only.

* base is the T13 speed control.
* masks adds exact incremental pawn occupancy and memory allocation only.
* hot adds a constant hot offset to 256 channels at every evaluation, no lookup.
* tags adds direct cache index and exact tag loads, updates, and live offset reads. No pair recomputation.
* trace is the T17 implementation with counters of probes, misses and refreshed pair features. Compare its cost with the actual T17 price. Counters add overhead.
* slim is T17 with 64 channels per perspective. This probes the cost of shrinking the feature, without changing the hit logic or allocating fewer cache rows.

Rotate cores after each full pass. All six run the same position concurrently. Aggregate fixed-node throughput by arm and bootstrap whole positions. Interpret as bottleneck diagnosis, different mixtures can affect cache sharing. No training unless an implementation meets the previous cost target and separately passes nonzero checks. If recomputation dominates, consider a cheap incremental replacement. If lookup and adjoining changes dominate, evaluate whether the available alternatives have better expected return. Reassess all directions after this test. No playing-strength inference.

Run python -B prepare.py then python -B run.py then python -B analyse.py. Local artifacts only.
