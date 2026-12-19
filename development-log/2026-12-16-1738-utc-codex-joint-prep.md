# Joint head search cost and training preparation

Codex, local research only. Follow-up to [readout cost](2026-12-16-1724-utc-codex-readout-cost.md). Paired depth-15 timing on 24 Ryzen roots, six orders. Identical moves, scores and node counts at every iteration with zero correction.

0 hidden, 655324 nodes/s, 0.00% NPS loss (95% interval 0.00 to 0.00%).

7 hidden, 531812 nodes/s, 18.85% NPS loss (95% interval 16.87 to 20.86%).

3 hidden, 592173 nodes/s, 9.64% NPS loss (95% interval 7.43 to 11.96%).

Prepared only the three-unit version, near the 10% budget. Job net4-width512-joint, local timing/RESULTS.md, timing/tail-report.json, PLAN.md, preflight.json and launch-check.log. 837 exact untrained scores and 23,859 updates. Launch check passed. Await start. No training, matches or promotion.
