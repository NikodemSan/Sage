# Sibling comparisons with replay on Product 1024

Codex, 19 December 2026 UTC. Isolated preparation only. The starting point is Test 20, the locally self-trained Product 1024 after 198,144 updates, used with the Test 21 search derived from Sage EPYC 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38. The shared baseline stays unchanged. No new inference path is required.

## Question and decision

Does supervised ordering of two plausible quiet moves from the same parent improve the exported network's choices while retaining broad score accuracy? This intervention combines a new source, a relative loss and a short continuation. It cannot isolate each cause. The archive can contain engine bias and shallow errors. A better fit alone does not establish Elo.

Scheduling amendment on 19 December, before pilot sampling or any GPU work. The original T23 confirmation failed during a shutdown. Its failure stays recorded. The timing guard in ../net4-product1024-recovery/concluded.py requires a complete independent replay of 262 ordinary and 98 supplemental games with original failures retained. It confers no qualification for competition and uses no score to decide eligibility. The initial draft is in pre-recovery. Require this replay and both source-quality reports from net4-sibling-labels to pass their predeclared gates before GPU preflight or fitting. The local source builder provides its own gate. Neither command here downloads anything. Use exactly the locked pilot sample from net4-sibling-source, split by source frame. Training rows and holdout rows each contain both children of a parent. Exclude protected positions and source-quality frames. The source builder excludes holdout keys from all 811,597,824 original training rows and excludes the 262,144 validation rows from the new sample. Mask protected boards in additional absolute replay too. Keys are board and side to move. Neither related positions nor prior exposure to similar openings can be ruled out.

Predeclare a single final export. Require all of the following before considering games against the unchanged Test 20 model with identical Test 21 search.

* On held-out pairs, reduce mean archive disagreement cost by at least 2 percent of the parent's cost. Use the archived gap in cp for a reversed choice and half for an exact tie. Require the lower endpoint of a paired 95 percent interval for parent minus trial to exceed zero. Use 20,000 whole-frame resamples with replacement, weighting rows equally within a resample, seed 191226. With only 16 holdout frames the interval is approximate.
* The existing 1,536-pair SF18 500k-node comparison must also point in the beneficial direction, using each reference gap clipped to +/-300 cp. These positions helped qualify the data source and the teacher is from the same engine family. This check is supportive only. Report the 120k result, material and color splits. No parameter selection on these starts.
* Final loss on the original 262,144 validation rows must be within 1 percent of Test 20 or better. Require the deployed MAE on the reused 837 protected positions to increase by at most 1 cp. Check integer parity, export bounds, every protected position and all 23,859 incremental legal checks before games. Archive failures as well as successes.

A passing pilot earns a timed screen, with separate predeclared paired openings and stopping rule. Preserve failed or neutral results. No match launch, promotion or publication is part of this worker.

## Frozen recipe

Use the original self-trained epoch-4.npz SHA-256 b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2 and resume.pt SHA-256 61bae954b36dac46b17133fb7816569181127269c62f740a289d554039a1075a under net4-product1024/fast/run-4. Restore model and Adam, keep quantization-aware training on for one pass over the shuffled sibling rows. No other epochs or candidates. Use 4,096 sibling pairs and 8,192 absolute replay rows per fused forward. Load the first required groups from the next original three-stream shuffle, epoch index 4, then shuffle the 8,454,144 replay rows per group on the GPU with seed 191226 plus group number. Use ceil(number of pairs / 4096) updates. Ignore padded pairs on the final step. Learning rate follows one cosine from 0.00005 to 0.00001. GPU atomics can vary.

For the child side to move a lower score is better for the parent. Archive targets are child 1 minus child 0 in raw cp. Apply the continuous training approximation to the deployed scale to each prediction before subtraction, using (208 + floor(nonking material / 120)) / 256 times (1 - halfmove / 212). The material values are 100, 320, 330, 500 and 900 per side. There is no mop-up at seven or more pieces. Compare sigmoid(predicted gap / 400) and sigmoid(archive gap / 400) by squared error. The replay target is unchanged from Test 20, with score factor 0.32, lambda 0.95 and 5 percent game result. Sum one error per valid pair and per valid replay row and divide by 16,384. Only the held-out evaluation uses integer floors after each step of deployed scaling.

The accumulator bias is the final weight row and is added exactly once per perspective. Padding contributes zero. The integer head bias is packed at the end of each 1,025-entry head. Saved labels, source counts, comparisons, recipe, optimizer and network remain local.

## Commands on the desktop

From this directory with no concurrent timed match or other GPU job, use PowerShell. Run the last command only if preflight succeeds.

~~~powershell
$python = '../net4-data-rebuild/.venv/Scripts/python.exe'
& $python -B selftest.py
& $python -B -u train.py check
& $python -B -u train.py start
~~~

Use the same interpreter and -B with train.py pause, status or resume. A pause writes a request. Wait for paused status. Loading a replay group and final verification can take longer than a batch. Resume validates the preflight and the latest complete checkpoint. The Windows lock rejects duplicate workers. Starting again in a used run directory is blocked. Preflight checks zero-update export and optimizer roundtrip, the original validation loss, full and partial fused versus dense batches and relative gradient error below 5e-6. It creates preflight.json only on success. Events and status are in events.jsonl and status.json. A failed run records errors.log. Final outputs under run include recipe.json, progress.json, resume.pt, candidate.npz, comparison.npz, incremental.json and result.json. No raw data redistribution.

Local hardware is the GTX 1660 on the Ryzen desktop. Use the original training environment, Python 3.12.10 and PyTorch 2.9.1+cu126. CPU-only checks do not establish that the CUDA or training phases passed.
