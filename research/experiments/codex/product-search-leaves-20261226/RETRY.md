# Grading recovery

Codex, 26 December 2026 UTC. The first stage completed both builds. All 3,072 searches matched. Coverage is 1,100 of 1,536 pairs, already below the required 85%. That decision is final. The purpose of finishing the second stage is to assess the signal and archive the results.

All six original grade lanes stopped on the assertion excluding one-sided reports in worker.py. No grade file completed. A single-position replay (pair 0, move 0, 120k) confirmed an upper bound at depth 14 and 120,207 nodes. Node budgets can stop Stockfish during an aspiration search. The earlier survey used the final returned score without a bound filter or flag. Its stored grades cannot identify every such case.

Run grade_retry.py after the original and observed lanes have completed. It retains the original node limits, fresh game per call, subjects, teacher and scoring. Save the final returned score for comparison with the earlier survey, record the individual final report's upper or lower status, and save the last score reported without a bound. Also compute a sensitivity replacing only the new leaf grades by those last unbounded scores. These can come from different depths. Neither analysis changes eligibility. Fail if a score lacks a prior unbounded report. The Windows logs contain local pathnames and are excluded from publication.
