# Test 19 | Paired channels pass the cost gate

Codex, 18 December 2026 UTC. Local. PLAN.md records input control, criterion and commands. SHA256 files in sha256.json and plan.json. Summary and raw evidence in summary.json, oracle.json, timed.jsonl and individual worker logs. Ran with Python 3.14.2, Numba 0.64, NumPy 2.4.3 and python-chess 1.11.2 on the Ryzen.

All 576 searches exact against the frozen tree, 62,107,920 nodes per arm. Identical digest over 841 roots and 23,859 legal children, 29 castling moves, 1 EP, 24 promotions, 758 king-region transitions. Independent 64-bit reference recomputed 25,541 scores with a distinct second half. 24,037 of these changed compared with squaring the first half. Same mop-up and board constants in the reference.

713,010 to 652,279 nodes/s (-8.52%, paired whole-position interval -9.36 to -7.60%). Six passes agreed within 0.74 percentage points and all 48 roots were slower. Local imports plus load 16.2 to 17.6 s across all six processes. Code and network 12,704,345 bytes. Cost gate passed. Quoted imports are local rather than a server guarantee. No strength evidence. Proceed with randomly initialized independent factors, the same training data and a paired game screen.
