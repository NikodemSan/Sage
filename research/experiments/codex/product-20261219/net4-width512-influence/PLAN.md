Codex | 2026-12-17 UTC | test 1 in the new three-test review cycle.
Goal: competition Elo. Question: Does correcting one near-threshold search decision help
the actual root move more than reversing a similarly placed valid decision?
One root per remaining 72 TWIC Stage1 games. Disjoint from frontier, reused in older screens.
Conventional 512, 5df4e2f, TT 128 MiB, 163840 nodes each incl partial iteration as usual,
no rescue. Check against cap-only build. No nulls, direct negamax to qsearch, no TT hit,
no check, no SEE>=0 capture or promotion, null window, |beta|<=250, gap 0..24 to
cut boundary on either side. Nodes 32768 to 155648 inclusive. Sample independently
of teacher. Per direction top 4 by count of ancestors carrying this best score, then
4 random remaining per game. No repeated child board in a game.
SF18 30k and 120k fresh child nodes, both >=15cp beyond boundary on same side
for stable classification. Mirror the one corrected stand across beta-0.5 in isolation.
No change to raw evaluation. Verify target key, node, window, original stand and ply.
Primary measure mean root improvement on stable disagreements at matched nodes, compare
stable agreement flips matched within game and direction and stratum, nearest margin.
Include unchanged moves as zero. Grade changed moves on both sides with fresh SF18 at
500k nodes. Sensitivity at 120k. Use root bootstrap and report flips, sample and
limitations. No Elo claim. Screening for leverage only. After three distinct hypothesis
tests pause experimental selection to review full research and reassess Elo prospects.
