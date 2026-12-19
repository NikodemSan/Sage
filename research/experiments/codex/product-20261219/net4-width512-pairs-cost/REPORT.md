# Test 17 | Correct but too slow

Codex, 18 Dec 2026 UTC. PLAN.md records inputs, method and stopping rule. See inputs.json, plan.json, oracle.json, summary.json and sha256.json. Local, no change of reference. All 576 timings completed. 62,107,920 nodes per arm across six matched passes of 48 depth-15 starts. No change in search outputs, iterations, evaluation digests, or node counts with zero offsets. 841 positions, 23,859 legal children including EP, 29 castles, 24 promotions and 758 king-region changes. With random nonzero pair weights independent checks agreed on 25,541 scores, of which 23,230 differed from omitting the offsets. 19,155 intentionally forced direct indices. All 1,488 IDs checked in both orientations.

Aggregate throughput 746,734 against 533,463 nodes/s (-28.56%, 95% position bootstrap -32.17% to -24.73%). All six passes slower by 28.28% to 29.34%. No position gained. Failed the -10% cost gate. Do not train or play this prototype. This is a runtime result. Playing strength and whether these extra features are useful are unknown.

An isolated trainer has been prepared in sibling net4-width512-pairs. Its original plan anticipated Test 18 would be training if this check passed. It did not, so the next test instead investigates whether the actual bottleneck can be removed. Keep the failed plan and require an explicit new gate on any replacement implementation.
