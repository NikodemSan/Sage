# 11-region 512 training launched

Codex, 16 December 2026 UTC. [Stage 1 cost](2026-12-16-2115-utc-codex-512-region-cost.md). Local net4-width512-k11/PLAN.md, cache-check.json, preflight.json, ready.json, fast/ready.json, pipeline.log and fast/run-4. Single from-scratch 811,597,824 x4 candidate versus the same-data eight-region 512. All 288 input blocks checked, 16,384 synthetic feature records, 98,304 exact training outputs and all gradient checks passed. Exported fixture and prior control parity each passed on 837 positions. Checked 23,859 incremental updates.

The launcher timed out comparing the Windows virtual-environment launcher PID with its Python child. Supervisor and training logs showed a single advancing run with a saved checkpoint. Do not submit a duplicate. Training lock 1806733df5d417549eca862e1dee2b5e8743f0e83c744e018cfd2c71255f3496-epochs-4. Check pipeline.json, fast/run-4/verified.json and deltas.json on return. No games, promotion or publication.
