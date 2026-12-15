# Net 4 shape, engine-game data

Codex, 15 December 2026 UTC. Local preparation only. Start once after human approval. From this directory run the following with the existing Windows Python.

    python -B launch.py

This verifies the lock and exits. Only after the human says yes use the start switch, then verify run/status.json and a positive step in run/training.log. The independent worker continues if chat closes. Keep Windows awake. No automatic wake or scheduled launch.

    python -B launch.py --start

Use --resume after an interruption with a saved run/resume.pt and a stopped worker. Each group is 516 batches. Resume restores the optimizer, schedule step and exact group permutation, though CUDA reductions can vary. A restart can repeat the unfinished group.

## Question and controls

Can a new self-trained 256-wide residual NNUE outperform Net 4 without reducing search speed? Net 4 used successive training stages, with heavy Lichess use and about 4.6M original self-play positions. Net 5 width and loss gains did not establish a reliable longer-clock gain. Keep default Sage EPYC 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 and Net 4 e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6 unchanged for comparison. Use its exact sl_spec, zboard and zeval. Training definition from training/nnue_common.py at 306d3fe873e5d96507d2d793895b22b6f570fbe3. No engine search changes. No third-party weights, warm start or mirror feature in run one. Net 4 is loaded only for reference checks. The new recipe changes data, initialization, label conversion and schedule together. It cannot isolate their contributions. A mirrored run should reuse this data and schedule with matched compute.

## Inputs

[Stockfish master binpacks](https://huggingface.co/datasets/official-stockfish/master-binpacks/tree/1e095a758c630bc58d0b6dac4da44fcd38ac89c2), Stockfish contributors, ODbL as identified by the dataset card. The local data derivative is for offline training. Retain attribution, revision, transformations and review the licence before redistribution. The Sage competition permits annotated training data and requires self-trained weights. No upstream binary, dataset or trainer ships with the player.

- Training uses 24 dispersed 64 MiB byte ranges each from data_pv-2_diff-100_nodes-5000, multinet_pv-2_diff-100_nodes-5000 and nodes5000pv2_UHO. Preserve complete BINP chunks and local SHA-256 for each slice. Pinned HTTPS ranges are independently hashed locally. Whole remote files were not downloaded for full-file hash verification.
- Validation uses a separate wrongIsRight_nodes5000pv2 slice. Exclude the first 300,000 eligible positions of the first range per source used for calibration. Original game IDs unavailable. Separate files and no overlapping board-plus-side keys do not guarantee unrelated openings, games or no overlap with historical Net 4 training.
- Reject score sentinel and extreme labels above 3000 raw units, invalid outcomes, early plies below 12, halfmove counters at least 80, four or fewer pieces, check, capture, promotion, en passant and illegal recorded moves. Take a deterministic one-third board hash sample, then deduplicate globally by placement plus side. Ignore clocks and rights in that key because the neural input omits both. Hash collisions can conservatively drop extra rows. Each training slice contributes 2,818,048 rows, held-out slice 262,144. Extra raw positions remain available. Labels from the same games are correlated.
- Independent local Stockfish 18 AVX2 calibration with 10,000 nodes per position, single thread, 16 MiB and reset between positions. See scale.json, labels0-3.json and coverage.json. Use 0.32 cp per archive unit as an empirical approximation, with sign from the mover perspective. The first three midrange median ratios were 0.337, 0.375 and 0.335. A wider sample up to 1,500 raw units gave origin-constrained slopes 0.290, 0.318 and 0.337 after excluding absent or extreme teacher scores. No guarantee of a common exact conversion.
- Independent practical check from saved pin games against v9 and the clock variant. See external.py for sampling. Stockfish 18 at 30,000 nodes per FEN, one thread, 32 MiB. Keep quiet unbounded scores up to 1000 cp absolute. audit.py removes exact board-plus-side matches to training or validation. This test measures static agreement with a finite teacher on game positions, subject to selection and missing earlier repetition history. It cannot measure Elo.

## Frozen training recipe

The GTX 1660 uses CUDA float32, seed 151226, unmodified SageNet with eight king buckets, 256 hidden channels, eight material heads and no file mirroring. One group contains a randomly paired slice from each training source. Shuffle groups and rows deterministically each pass. Four passes through 202,899,456 rows, batch 16,384, Adam, cosine learning rate 0.002 to 0.00002. Total 49,536 updates, final quarter with quantization-aware training. Sigmoid MSE at scale 400, 95% converted score and 5% game result. The outcome weight is intentionally modest because historical result provenance and scale are uncertain.

Record validation loss each epoch and export all four. Evaluate the final quantized epoch as the primary candidate against Net 4 on exactly the same protected tests. Require integer parity with the pinned engine and safe accumulator bounds. Check the exported results, actual Ryzen speed and move quality before any paired 120+0.5 confirmation. A lower training loss alone cannot establish playing strength. No automatic match, publication or promotion.

## Reproduction notes

The data preparation environment uses local Python 3.14 with chess 1.11.2, NumPy 2.4.3 and Numba 0.64.0. Training uses the isolated .venv Python 3.12.10 and requirements.txt with torch from https://download.pytorch.org/whl/cu126. The conversion utility uses only offline reader headers from [Stockfish nnue-pytorch](https://github.com/official-stockfish/nnue-pytorch/tree/4582ecc6542b10e603db24b5c930abc2018e6271/data_loader/cpp/lib) checked out as upstream. Build each of decode.cpp, probe.cpp and thin.cpp with the same pattern.

    .venv/Scripts/python.exe -m ziglang c++ -std=c++20 -O3 -DNDEBUG -march=native -fconstexpr-steps=100000000 -Iupstream/data_loader/cpp/lib thin.cpp -o thin.exe
    python -B fetch.py 24

Use decode.exe raw/I-00.binpack sampleI.bin sampleI.tsv 300000 and probe.exe raw/I-00.binpack NUL probeI.tsv 300000 for I=0,1,2,3. Run calibrate.py, external.py, build.py, audit.py and coverage.py with Python 3.14 from this directory. Local archived games and the Stockfish binary are required only for data preparation. The converted manifest and test set suffice to train. Use python -B launch.py --probe to check the detached CUDA forward path, then .venv/Scripts/python.exe -B seal.py to verify the reference and lock the plan. Those preparation commands never update weights. Do not regenerate inputs during a live run.
