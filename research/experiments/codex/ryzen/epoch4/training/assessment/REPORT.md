# Sage fresh-data run 1

Codex, 15 December 2026 UTC. Local, verified training and preliminary move screen. No match, Elo claim, baseline change or publication.

## Decision

Keep the fourth export as the preselected candidate for a colour-reversed paired game screen against Net 4. Test it before scaling to 812 million distinct positions. It reduced static error on saved game positions, with little change in search throughput. The direction of any game benefit remains uncertain. Epoch two had slightly lower saved-game error and epoch three slightly lower archive loss. Selecting one of them after seeing the results would compromise the planned comparison.

## Training

See [frozen recipe](../PLAN.md), [input audit](../audit.json) and [optimised worker](../fast/REPORT.md). Net 4 shape from scratch, unchanged search in Sage EPYC 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38. Same size, no file mirroring. GTX 1660 with torch 2.9.1+cu126 under Windows. 202,899,456 distinct training rows over four passes gave 811,597,824 row presentations. Launch at 12:08:12 UTC to verified completion at 12:14:10 took 357.84 s. Mean throughput including startup and validation was 2.27 million rows/s. The worker reported 2.51 million/s over the update loop. GPU samples during training were around 1.8 to 1.9 GiB total usage. The main input group uses 580.5 MiB and its shuffle array uses 64.5 MiB.

[Run audit](run-check.json) verified the original locks, 865 expected progress records, four export hashes, all four Adam parameter steps and final step 49,536. Re-exporting the checkpoint reproduced all six inference arrays exactly. Conservative maximum accumulator magnitude was 20,050. [Primary export](../fast/run/epoch-4.npz) SHA-256 e6ddee59172260668b4bb16c4a2ec58bb2e718eb93fb973739431511354b3194. [Status](../fast/run/status.json) and [raw log](../fast/run/training.log).

## Static evaluation

Each integer evaluator agreed with the pinned engine on all 837 held-out quiet positions from actual games. Reference labels used Stockfish 18 at 30,000 nodes. See [scores](static.json). Archive validation is 262,144 separate positions with a different target. Archive labels and calibration, data mix, initialization and schedule all changed together.

| Export | Archive loss | Mean absolute error, cp | Sigmoid MSE on games |
| --- | ---: | ---: | ---: |
| Net 4 | 0.004577 | 67.98 | 0.002681 |
| Pass 1 | 0.002920 | 53.43 | 0.001957 |
| Pass 2 | 0.002796 | 52.31 | 0.001784 |
| Pass 3 | 0.002476 | 54.20 | 0.001891 |
| Pass 4 | 0.002488 | 52.59 | 0.001801 |

Pass four reduced average absolute error by 15.38 cp, or 22.6%. The paired resampling interval for the reduction was 9.89 to 21.16 cp. Median error fell from 45 to 36 cp. Mean error fell from 88.41 to 64.28 cp at 7-12 pieces, 70.07 to 55.82 at 13-20 and 45.01 to 37.43 at 21-32.

## Move quality

[Plan](plan.json), [paired results](search.json), [stream audit](stream-check.json). Six separate single-thread workers on Ryzen cores with logical IDs 0, 2, 4, 6, 8, 10. Default pin code copied from git into engine/. Alternated search order, cleared search histories and TT for each FEN, no prior game history. All 1,674 searches completed depth 12. Aggregate throughput was 633,401 vs 629,614 nodes/s (-0.6%). New net used 44.07M vs 42.82M nodes (+2.9%) and 70.00 vs 67.61 aggregate search seconds. Reset time excluded. This fixed-depth test does not reproduce competition clock management.

The new net matched the 30k-node reference move 405 times vs 415 for Net 4. For 423 different choices the primary comparison forced each root move separately using Stockfish 18, 60k nodes, one thread, 32 MiB, fresh state. Scores from the mover's side clipped to +/-500 cp, ties for identical moves. The planned mean delta including all 837 positions was +1.08 cp, 95% interval -0.67 to +2.97. Counts above +20 and below -20 cp were 83 and 56 respectively. Both sides had five >100 cp advantages.

The merged UCI records flagged 273 pairs with at least one bound. A follow-up replay captured all individual score messages. All 846 final scores reproduced, but 406 were bounds. Using the last unbounded score per move yielded +1.47 cp, interval -0.30 to +3.26, with 79 vs 56 beyond 20 cp. This sensitivity check can compare different completed depths. Both summaries remain inconclusive. All intervals use 10,000 paired bootstrap resamples of 165 source/CPU/opening-pair groups, seed 151226. Related openings, quiet-position selection and finite teacher limits restrict generalisation. No conversion to Elo.

## Reproduction

Commands used from the experiment root. The start command was issued once on the approved run. Only repeat in an independent prepared folder with no prior run. Python without the venv is the local Python 3.14.2, Numba 0.64.0, chess 1.11.2, NumPy 2.4.3. See plan.json for the pinned files, teacher hash and input identity. Raw rows are lane-0.json through lane-5.json and stream-0.json through stream-5.json. They reference test.json by row index. Local manifest in evidence.json.

    .venv/Scripts/python.exe -B fast/control.py --start
    .venv/Scripts/python.exe -B assessment/check_run.py
    .venv/Scripts/python.exe -B assessment/analyse.py static
    python -B assessment/screen.py
    python -B assessment/analyse.py search
    python -B assessment/check_grades.py

