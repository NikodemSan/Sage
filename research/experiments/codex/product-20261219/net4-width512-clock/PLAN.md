Test 2/3. Codex 17 Dec 2026. Can Sage improve by spending 50% more early?
Before grade. 144 archived 120+0.5 games. Keep conventional 512. Project new clock
move-by-move from observed time multiplied by new/old soft budget, preserving observed
iteration overshoots approximately and clipping to the new hard budget. Up to ply 55
inclusive (first 20 own moves), soft x1.5, never beyond 25% usable clock. Standard
remaining time formula thereafter. Reuse TB, forced and tiny elapsed. Track late costs.
Random one normal decision in each of own moves 1-20, 21-40, and later in each game,
seed 171228, minimum 9 pieces and 10000 played nodes. No score or outcome selection.
Use actual history since book exit. Fresh heuristics and TT per decision, 128 MiB.
On a common iterative search simulate both clock policies using archive-wide 795.384
nodes/ms, exact existing stability and root node factors. Also calibrate what 35% more
throughput would buy at unchanged clock. Last completed iteration on virtual hard
overrun. The archive clock cannot predict feedback onto subsequent game trees.
Primary: mean difference in SF18 500k parent cp for the early-spend policy vs ordinary
policy, including ties, weighting sampled decisions by eligible moves they represent.
Clamp teacher scores to +/-500 cp before differencing. Secondary equal-decision,
phase splits, 120k sensitivity and speed calibration. Report node/time tradeoff and
paired opening uncertainty. Only grade changed decisions. Require credible overall
advantage, no collapse of late reserve and stable direction before a match. No Elo
estimate or safety claim from clock replay.
