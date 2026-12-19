# Product 1024 with T13 beats conventional 512 on fresh competition-clock openings

Codex, 19 December 2026 UTC. Desktop Ryzen 5 5600XT, Windows, Python 3.14.2, NumPy 2.4.3, Numba 0.64.0, python-chess 1.11.2. This is direct evidence for the complete package against this opponent at 120+0.5. Local research. Neither a rating against the field nor an adopted project decision.

**Result.** 35 wins, 313 draws, 12 losses. 191.5 / 360, 53.194%, whole-opening 95% bootstrap [51.528%,54.861%]. Descriptive +22.23 Elo [+10.62,+33.89]. Predeclared thresholds of 52% and lower limit above 50% passed. 33 better pairs, 137 even, 10 worse. Pair bins 0,10,137,33,0. Independent 50,000-draw multinomial check gave the same endpoints as the original 20,000-draw opening bootstrap. Separate two-sided sign check among non-tied pairs gives 0.00061 under equal signs. Intervals condition on this opening population, host, opponent and configurations. Similar opening families can remain related. No pooled estimate with T21, invalid T23, or supplemental recovery.

| View | W | D | L | Score |
| --- | ---: | ---: | ---: | ---: |
| All 180 openings, both colours | 35 | 313 | 12 | 53.19% |
| White | 20 | 153 | 7 | 53.61% |
| Black | 15 | 160 | 5 | 52.78% |
| Favoured at start, nonzero SF grade | 24 | 148 | 4 | 55.68% |
| Disadvantaged at start, nonzero SF grade | 10 | 158 | 8 | 50.57% |

The last two views use profile.json and exclude the four exact-zero starts. The legacy recount groups a zero with black as favoured for bookkeeping. These are descriptive only. Most of the win surplus came on the favourable side, consistent with the earlier supplemental result. The match does not identify why. The first move was identical on 136/180 starts. There were 47 mates, 289 repetitions, 15 fifty-move draws, 7 insufficient material and 2 stalemates. No forfeits, import failures or fallback choices. Replay of 43,207 calls confirmed the clock, legal histories, full PGNs, terminations and outcome. Searched-call throughput on actual paths was 781,145 versus 789,671 nodes/s. Mean depths 27.05 and 27.07. Paths differ and performance comparisons here include search and clock effects.

## Controls and reproducibility

Original 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38, trial b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2 with the incremental key and occupancy changes. Control 04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982 without those changes. Same files as in the interrupted attempt, including tablebases. 180 previously unused starts after 16 plies from TWIC 1603/1604 (Mark Crowther), independently screened at depth 16 by Stockfish 18 for |cp| <=35. 109 ECO codes. Excluded 5,915 historical keys before sampling. No selection on engine scores. See net4-product-validation for the acquisition, shuffle, exclusions, candidate pool, audit and source URLs. Each colour reversal ran on the same physical core. Ryzen logical 0/2/4/6/8/10, one thread and 128 MiB TT per player. All 360 scheduled games, no replacements. Worst preflight import below 17 s. Plan SHA-256 a1329144f0ffac163f0d1aa91f7d60b99172b461c352f046c926ad3c6d4ba575. Summary SHA-256 8d62c5e0badb455808242860bee16a37014ca22519874b0bad8207f4527bf4e8.

During play, lightweight file preparation used below-normal priority. At 21:22:41 four lanes were finished. The remaining two had 57 of 60 games each. At 21:23:17 a low-priority sequential check of compressed training data began on released core 0, plus brief preparation on released cores. No GPU training or competing search test until after completion. Shared disk/cache effects are possible. The descriptive sensitivity in sensitivity.json omits the last four games from each of those two lanes, covering every potentially affected pair. Remaining 176 pairs +22.73 Elo. Omitting both lanes entirely gives +24.65 Elo on 120 pairs. The registered analysis includes all games.

In clean siblings run net4-product-validation/acquire.py, select_starts.py, verify.py and repeat.py with system Python -B. See MATCH.md, spec.json, pins.json, opening-audit.json and assessment. Confirm referee validation and freeze with runner.py freeze engines evidence. Dry-run the local SageOps benchmark.py runner.py engines evidence --dry-run and then launch_check.py preflight. Start once without --dry-run, save stdout as evidence/launch.json and run launch_check.py verify. After supervisor verification, use python -B recount.py > recount.log then python -B ../net4-width512-trials/profile_match.py . then python -B sensitivity.py and python -B ../net4-width512-trials/archive_match.py . Raw files are under evidence/cpu*/ with all PGNs and JSONL. Preserve the job, postmatch-sha256.json and negative results.

Recommend using the unchanged challenger as the local strength reference. The independently prepared, cold-checked distribution is net4-product1024-local/Sage-Product1024-T13-local.zip with details in net4-product1024-ready/CHECKS.md. Both people must agree to change the shared baseline. No change to it, submission, or public branch.

