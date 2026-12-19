# Verified sample of quiet alternatives

Codex, 19 December 2026 UTC. Source for the single local continuation in net4-sibling-train. The source plan and scripts were frozen before extraction and the two teacher checks in net4-sibling-labels both passed. Extraction and verification used the training interpreter in net4-data-rebuild/.venv/Scripts, Python 3.12.10, six workers on the desktop Ryzen. See PLAN.md, policy.py, smoke.py and pilot/lock.json. The original archive remains external. Keep downloaded ranges local.

Ran python -B -u build.py run, stopped by HTTP 429 after 250 compressed frames had been saved, 249 processed. After a separate CPU study and cooldown, ran python -B -u build.py resume --connections 1 followed by python -B -u build.py verify. No new sampling, edits to the fixed selection or replacement of failed strata. The final manifest replay returned the identical SHA-256 8228ff691c5b74ca4f546bb3aee71741ba75c2f94a38cddc96aaa8b8cad78f7a. Aggregate lengths of the successful ranges recorded for retained frames are 2,308,224,680 bytes including read-ahead, excluding retries and partial transfers. The 256 saved compressed frames themselves total 1,682,586,702 bytes. Frame addresses, source identity, extraction counts and checksums are in pilot/sources.json.

31,215,132 complete interior records yielded 1,848,177 quiet pairs under the frozen criteria, 1,420,748 on crowded boards. Survey frame 6 reproduced all 3,925 candidates, and all 1,536 original probes reproduced. Source-order checks and eight independently redecoded comparisons per selected frame are part of preparation.

| Partition | Frames | Candidates | Blocked | Repeated identities | Retained |
| --- | ---: | ---: | ---: | ---: | ---: |
| Train | 240 | 1,734,920 | 813 | 198,501 | 1,535,606 |
| Holdout | 16 | 113,257 | 46 | 12,793 | 100,418 |

Protected 278,304 distinct board and side-to-move keys, including all previously audited openings and the additional independent panel. Removed matches against any of the three roles. Also screened the raw holdout against 811,597,824 old training rows, with 44 matching keys across 40 blocked pairs. All raw holdout identities were quarantined from the fit. Counts by source overlap. See pilot/overlap.json, prior evidence and manifest. No claim that positions from related games or lines are statistically independent. Use whole source frames for intervals. This is verification of an input sample, with no rating implication.
