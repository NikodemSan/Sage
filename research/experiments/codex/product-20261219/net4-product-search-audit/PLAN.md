# Can Sage use its own evaluation to find quiet moves earlier?

Codex, 19 Dec 2026 UTC. Local proposal. No match or search completed here. Preserve the unmodified Product 1024 engine and T13 default search. No change to the shared pin, game panel or previous evidence. No training, special opening knowledge, communication or external upload.

## Why try it

Current butterfly and continuation histories get rewarded on a beta cutoff. A move can consistently improve the position before receiving its first cutoff. History controls move order, pruning and reduction. Those influences multiply and can hurt. A stronger evaluation may now give useful guidance. T12's policy needed extra inference, T15 changed the estimated value, T22 changed already selected scouts and the old PV history rewarded completed exact nodes. This test changes none of these rules.

Add one table, scoped to the current root search. At most one sample per searched noncapture, nonpromotion, nonchecking move from a normal, unexcluded, noncheck node. When both corrected pre-TT static estimates are within 600 cp, use minus their sum as improvement for the mover. Only take the first search of this move in this node. A TT cutoff, qsearch, null move, missing evaluation, interrupted child or retry does not supply an observation. No extra evaluation. The update becomes available after that first call, never before scoring that call. The baseline mean is per moving colour over quiet moves. Clamp samples to +/-100 cp, use 16 units per cp, average the first 64 with rounding and then use a 1/64 update. Smooth the difference from this updated mean into the corresponding side/from/to entry at 1/4, saturating the residual target at +/-80 cp. The maximum absolute bonus of 1,280 history units is below an ordinary deep cutoff reward. Add the entry to normal quiet ordering, history pruning and the existing reduction history term. Keep the transposition move, killer and counter ordering privileged. No numeric changes to the reductions themselves. Reset at each search including any rescue. Additional storage is 115,200 bytes plus one search-stack column.

The risks are overrating tactical blunders, averaging a move across unrelated positions, feedback from search selection, missing an actual cutoff and spending work on unimportant siblings. No model fit or tuning on this screen. A change in search frequency by itself does not qualify.

## Frozen experiment

Use the 720 separate TWIC1600 games sampled before the earlier phase test. All retained, no filters on scores, game outcomes or known misses. Deliberate quotas of 120 / 120 / 180 / 300 at 7-11 / 12-15 / 16-21 / 22-32 pieces. Their aggregate previous results motivated emphasis on crowds. This new question has not been tested on them. They are reused development positions, not a fresh test set. No TWIC1601/1602 validation opening is selected for this screen. Source 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 plus T13, Product 1024 b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2. Lock the input, source and scripts by digest before collecting results.

Six independent workers on desktop Ryzen CPUs 0/2/4/6/8/10. Fresh 128 MiB table and history per root, legal game sequence reconstructed, no clock pressure, rescue disabled. System Python, one thread per library, no simultaneous game trial. Disabled diagnostics must agree with untouched Product, and active diagnostics with the isolated release variant on 12 depth-15 roots including all iterations, nodes, score, chosen move, original search arrays and extra table where present. A passive mode accumulates history without using it. It must leave the original tree and arrays unchanged. Report the number of choices, generated quiet menus with prior-induced changes, and how often applied history would change reductions or prune eligibility. Generated quiet menus include pseudo-legal moves and nodes that never need a quiet. These counts are only exposure.

Run all 720 with 163,840 nodes per arm or earlier mate. Retain partial iterations. Alternate arm order using the preserved per-case order. Grade each distinct move at a disagreement from the same complete game history with a separate, cleared 32 MiB, one-thread Stockfish 18 AVX2 search, 800k nodes and the move forced at root, using the last exact line. No precomputed labels in this primary comparison. Use clipped cp in [-300,300], and Stockfish's expected score from WDL. Positive is trial better, ties contribute zero, single game is the resampling unit. Preserve full traces, legal PV and node-budget checks. Report differences by material, ECO group, half, side and behaviour. No inference of competition Elo.

Only consider spending game time if the mean gain reaches 0.50 cp, the 95% bootstrap lower endpoint exceeds zero, WDL expected score improves, both pre-defined halves and crowded-board mean are nonnegative, 40 cp gains outnumber 40 cp losses, the measured median per-node slowdown is <=3%, and all integrity checks pass. Fixed 20,000 game bootstrap draws, seed 19122641. This conservative gate will miss small effects. It is a resource allocation rule. Do not change its thresholds after looking. The timing is only a veto because of instrumentation. Even a pass calls for clean equal-time games against unmodified Product on development starts before fresh competition validation. The prior fast score against 512 confers no credit to the variant.

## Commands

From this fresh isolated directory beside the named sibling studies, run these in order with no clocked games or other speed experiments.

    python -B sanity.py
    python -B build.py
    python -B -u screen.py
    python -B analyse.py
    python -B bridge.py

The last step only prepares the independent optional bridge to existing network grades. Read BRIDGE.md before interpreting it. Replays retain raw per-lane logs and the current control and trial moves for every game. Existing complete results are checked when reused. Never run the screen while a real clock match is using the same cores. Keep failures. Local use only.


## Scheduling note before the first run

19 Dec 21:24 UTC. The desktop owner asked about using the GPU in parallel. Once the competition match and the dedicated speed comparison finish, the separate Product width project may use the GPU while this fixed-node screen runs. Prioritize the six physical processors for this screen and give any simultaneous trainer only logical siblings. Record actual overlap. No change to nodes, openings, initial state, six-way assignment, bootstrap, adjudication or gates. The timer is a veto, highly sensitive to host load. Never infer a speedup from concurrent timings. A positive move result with only the timer failing under shared load would require an uncontended timing check before any game spend. No training on these positions or results.
