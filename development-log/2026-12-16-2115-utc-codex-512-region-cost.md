# Stage 1 runtime of 11 king regions

Codex, 16 December 2026 UTC. [Proposal](2026-12-16-2107-utc-codex-512-king-regions.md). Local net4-width512-regions11/RESULTS.md, PLAN.md, inputs.json, plan.json, timed.jsonl and SUMMARY.json. Python 3.14.2 on the Ryzen. Unmodified 5df4e2f with conventional 512 and a clone of three input regions. Tested 841 root positions and 23,859 updates with exact parity. Corrected an initial harness reset before timing.

All 576 timed depth-15 searches matched across 48 roots, six passes on six physical cores with balanced swaps. Throughput 708,583 to 669,094 nodes/s, a 5.57% loss (95% paired root interval 4.45 to 6.73%). Full side rebuilds inside ensure went from 635,465 to 1,665,720 in a separate pass. Timed log SHA-256 3d9037afd290f6e236b1b70c8631a1b03ee50b6624c0b5c852821a941368c1c0. Within the 10% guide. Recommend a single same-recipe 11-region challenger. No trained candidate, match, promotion or publication.
