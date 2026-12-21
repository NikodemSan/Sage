# Desktop handoff for Product 2048

Codex, 20 December 2026 at 00:21 UTC. Stopped for planned PC shutdown. No scheduled actions or active Sage jobs. Confirm the PC is back before resuming. Use neither laptop nor AgentCourier.

- The supervisor and trainer both recorded paused at 134806 of 198144 steps. The first two of four exports are complete. 63338 steps remain. The next batch is at zero-based group 261, offset 130. The native routine recreates the permutation from the original group seed and reinstates the optimizer at that step.
- Native resume file ../net4-product2048/fast/run-4/resume.pt, SHA-256 afc475bd5d9f668108517bb644f81f9a55749873451335440935dbb6b187dba6. The independent copy in ../product2048-local-checkpoints/134806/ has the same digest and is on the same disk. Both check records are in this folder. The old verifier mislabeled seconds as minutes on the console. The corrected verifier agrees on all saved data and reports 78.5 minutes for training at the pre-pause rate. Allow additional time for validation and games.
- To recover, verify no active trainer and check the checkpoint using the training Python. From ../net4-product2048 run the two commands below, checking the first before the second. Resume once only. Use the normal pipeline, no new fit. Wait for the supervisor to finish without repeatedly checking progress.

```powershell
& ..\net4-data-rebuild\.venv\Scripts\python.exe -B ..\net4-product2048-screen\verify_pause.py
& ..\net4-data-rebuild\.venv\Scripts\python.exe -B pipeline.py resume
```

After the pipeline reaches complete and verifies all exports, use system Python from this folder for `python -B stage.py assess` then `python -B ordered.py` per [ORDER.md](../../product-20261219/net4-product2048-screen/ORDER.md). Keep the proxy result even on a miss. A failed technical check must be resolved before comparing. From the newly prepared match folder, verify frozen files, run the SageOps dry run and launch_check.py preflight, then use the established independent launcher once and verify the launch. Preserve the raw launch JSON, PGNs, move histories and machine logs. No heavy overlap during timed games.

Use the [existing match plan](../../product-20261219/net4-product2048-screen/MATCH.md). Product 2048 versus Product 1024 T13, 300 reversed opening pairs on six physical cores at 10+0.1. Verify games independently. A screening pass needs at least 52 percent with paired lower 95 percent endpoint above 50 percent and no technical faults. It does not promote a shared baseline.

Then do the overall review requested by the owner. Review 10 established Product 1024 T13 as the local reference, +22.23 Elo against conventional 512 on the fresh panel. Review 11 should include the quiet-history screen, the combined old-panel survey and diagnostic replay, and Product 2048 training and match. [Published replay and limitations](https://github.com/NikodemSan/Sage/tree/b5385ad6c9dc9cc50123a65c8db67c6ca8427556/research/experiments/codex/decision-replay-20261220). Do not infer an Elo result from teacher predictions or two interim exports. Do not alter the shared pin, main worktree or central documents.
