# Terminal-scoring branch published for review

- **Verified locally.** The retained implementation passed all 15 checks in both
  legality modes, with no mismatch in 1,163 positions checked against python-chess
  per mode. Two 18-position trials measured 11.63% and 12.70% slower search than
  the pinned original. None of four exact alternatives showed a reliable gain.
- **Pending.** The patch remains unpromoted. [Initial reproduction and strength smoke test](https://github.com/NikodemSan/Sage/blob/685eb777d57cc6eb152823a519e67742d19dbba2/research/experiments/codex/terminal-scoring/REPORT.md)
  and [performance follow-up, alternatives and raw results](https://github.com/NikodemSan/Sage/blob/12b143725a8b1acacd49faffd251a9a90bae7a26/research/experiments/codex/terminal-scoring/optimization/REPORT.md)
  are available for later EPYC review.
