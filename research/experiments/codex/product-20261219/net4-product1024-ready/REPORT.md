# Local package and cold-start audit

Codex, 19 December 2026 UTC. Ran python -B -u check.py on the Ryzen as specified by CHECKS.md. The scheduling dependency was amended before measuring to require verification of the separately recovered schedule. That job remains technically invalid. No scores from it enter this check. The original check is in pre-recovery. See checked.json SHA-256 0d78d8f066dae762822634f1f9a3e17cb5a068c2136ea20b705c71079a99d97c with per-interpreter fixtures and input pins. No engine code changes.

| Package | CPython | Cold through ready, s | Peak working set, bytes | Nodes over 24 histories |
| --- | --- | ---: | ---: | ---: |
| Product 1024 T13 | 3.12.10 | 21.89 | 352329728 | 1333509 |
| Product 1024 T13 | 3.14.2 | 13.54 | 399613952 | 1333509 |
| Conventional 512 | 3.12.10 | 17.51 | 345235456 | 1506366 |
| Conventional 512 | 3.14.2 | 13.10 | 393912320 | 1506366 |

All four one-off Windows launches cleared the local 30 s and 2 GB indicators. Each build reproduced its own depth-12 iteration traces, nodes, choices and scores across interpreters. All timed public calls returned legal moves with no fallback. The Windows Python 3.12 training environment uses NumPy 2.2.6 and Numba 0.61.2. The match uses NumPy 2.4.3 and Numba 0.64.0. Neither environment establishes timing in the Linux competition container. Room on Python 3.12 is about eight seconds on this single cold run. Retest before assuming heavier code can fit.

Exact match input sizes 17,062,789 and 10,765,846 bytes. The local zip in net4-product1024-local is 17,070,026 bytes with 78 entries. The 77 code, network and tablebase files agree with both T21 and T23. The unused inherited provenance file was replaced there only. Zip SHA-256 825b146ed72d98a4d48dd5a64bdb98786190d51e16ee6aec58696fa755128301. Use python -B build.py verify from that directory. No submission or baseline change.
