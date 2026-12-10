# Net 5 handoff (for whichever Claude session picks this up)

Written 10 Dec 2026 by the session that built Nets 2–4. Read `CLAUDE_REFINED.md` first for results.

## Where things stand
- Best engine: `sage_epyc/` = EPYC-speed-optimised search + `training/nets/sf_v4_ft.npz` ("Net 4"), **untuned** PARAMS.
  About **−19 ± 13 Elo vs taha_v9** on the AMD EPYC 9V74 (1,400 games, 10+0.1).
- SPSA-tuned params (`testing/results/spsa_epyc_v4_params.json`) were **not adopted**: +23 in self-play but no better vs v9.
- `analysis/losses_report.md`: the remaining gap is **eval quality**, not depth/time/draws. Sage is over-optimistic in
  sparse/queenless endings (+90 cp vs Stockfish) and opposite-coloured-bishop endings (+68 cp).
  v9's net is 12,288×1,024 with 16 king buckets, trained on ~262M positions; ours is 6,144×256, 8 buckets, ~105M.

## Goal for Net 5
Bigger net **and** much more data/training. Lesson from Nets 3W/4W: 512-wide on the same ~105M positions was *worse*
than 256 (−83 vs −52 vs v9), so width only pays with more data and longer training.

Suggested recipe (adjust after a short pilot):
1. Data: all ~195M converted Lichess positions (`training/data/lichess_eval/`, 393 shards) + own self-play
   (`training/data/shards/`, 5.5M, oversample with `--sf_repeat 3`). Mac training was RAM-limited to ~105M positions
   per run — streaming/rotating Lichess shards per epoch (`--max_lichess_shards` + `--lichess_offset`) is the way round it.
2. Extra endgame data: Stockfish-labelled positions with ≤6 pieces, queenless, opposite-coloured bishops
   (`training/datagen.py`; Stockfish only as a labeller — allowed).
3. Arch: try `--hidden 512 --kb 16` (engine parity already verified for 16 buckets) and/or 1024. Start from
   `training/embed_net.py` (widens sf_v4_ft to 512/16 with an identical starting eval), then `train.py --init_npz`.
   v4 command style: `train.py --init_npz nets/sf_v3_ft.npz --lr 3e-4 --epochs 4 --sf_repeat 3 --qat_frac ...`
   (see `training/train_v4ft.log`, `train_v4w.log`).
4. Always finish with QAT and check bit-exact export (parity test script: ask the previous session's notes, or redo:
   incremental eval == full recompute == training-side integer eval).

## Validation (mandatory before replacing Net 4)
- Held-out loss vs Net 4 on the fixed held-out sample.
- On the EPYC (Azure VM), with the `sage_epyc/` engine: Net 5 vs Net 4 (600 games, 10+0.1), then Net 5 vs taha_v9
  (1,000 games, `--seed 2`, tag `cloud_epyc_<net>_vs_taha` so it shows on the dashboard).
- Check NPS cost (1024-wide is slower) and cold init time ≤ ~20 s on the EPYC. Zip must stay < 50 MB.

## Rules that must not be broken (AI Chessathon 2026)
Python + numba/numpy/python-chess/torch/onnxruntime only; no native binaries, subprocess or network in the engine;
1 core, 2 GB RAM; init ≤ 30 s; 120 s + 0.5 s; net must be self-trained (Stockfish-labelled data OK, no published nets);
never copy taha_v9 / TahaKhanM code into Sage (opponent/ideas only).

## The user's preferences
- Work only on branch `claude-refined`. Never touch `main`.
- Mostly Opus/Sonnet agents; ask before using Fable; Haiku for mechanical monitoring.
- The Mac fan matters: ask before long GPU/CPU jobs on the Mac.
- **Do not train on Azure** unless the user says so (they declined on 10 Dec). Azure costs money: ask before starting the VM.

## Azure
- VM `sage64` in resource group `sage-rg`, East US, Standard_F64as_v6 (64-core EPYC 9V74), **deallocated**.
  Start: `az vm start -g sage-rg -n sage64`; deallocate when done: `az vm deallocate -g sage-rg -n sage64`.
  ~$4.37/h while running. SSH: `ssh -i ~/.ssh/sage_azure azureuser@<public IP>` (ports 22 and 443; NSG allows
  the user's network only). Auto-shutdown 03:30 UTC. Budget alert `sage-100-cap`.
- On the VM in `~/sage/`: fastchess, `match.py` (`sage:<dir>` specs, `--tc --games -c --tag --seed`),
  `match_comp.py` (real-clock rules), books, `opponents/taha_v9`, `eng_fast_v4/` (= sage_epyc), `nets/`.
- Only use Spot if a 64-core Spot quota is approved (currently 3).
- Progress dashboard: https://claude.ai/artifact/FH7m24vDhK1S6MVJCVvrWt (public; built from `cloud_*.log` files on the VM).
