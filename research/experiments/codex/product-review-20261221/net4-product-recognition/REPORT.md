# When the expected reply arrives

Codex, 21 December 2026 UTC, Ryzen 5 5600XT, CPython 3.14.2, chess 1.11.2. Verified historical readout. No engine launch or independent sample for this analysis. Product 1024 T13 b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2 on source 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38. Only the earlier 360-game 120+0.5 recovery sample is used. The independent confirmation games are outside this work.

Read PLAN.md for the question, selection and interpretation. From the net4-product-decisions 3M grades and games, the verified net4-product-paths final-pass traces, and the earlier net4-product-leverage join, we know 30 first persistent events in drawn or lost games had 21 or more pieces. In 18 of these the opponent played the deeper teacher reply to the played move. Compare Product's own successive searches, clipping each at +/-300 cp. Loss of 20 cp or more is counted regardless of subsequent recovery.

| Sample after teacher reply | Scored / selected | Median change at first next call | Drops >=20 | Median second | Median fourth |
| --- | --- | ---: | ---: | ---: | ---: |
| Predicted as best by Product | 10/10 | -5 | 4 | -30.5 | -34 |
| Other predicted best reply | 8/8 | -27 | 6 | -31 | -47 |
| Combined | 18/18 | -23.5 | 10 | -30.5 | -37.5 |
| All persistent first flags | 29/30 | -4 | 11 | -27 | -32 |
| All primary flags | 65/66 | -6 | 26 | -13 | -26 |
| Prior comparisons with 21+ pieces | 97/99 | 0 | 6 | 0 | 0 |
| All prior comparison rows | 218/223 | 0 | 12 | 0 | 0 |

The last two groups use all previous deep-graded comparisons, including the 60 selected for replay where applicable. Groups overlap. Available observations change at each horizon. Among the other 12 crowded persistent nonwins where the opponent deviated the next median was +6.5, with two drops of 20. On all 34 flagged deviations the median was +2.5. The later score moves partly measure new decisions. Of the 18 cases 14 start with the same three plies as the 3M line, 10 the same four. Scores can move even along agreed moves. Prediction and search depth are intertwined, the opponent and cases are selected, and the teacher alternative could have been the main omission. A negative score update is not an estimate of Elo or proof of an error mechanism.

Next compare both moves by searching each opponent response from the same post-search state. See ../net4-product-replyroots/PLAN.md. Do not privilege a move in production on this evidence.

Reproduce with python -B join.py then python -B recount.py. The latter independently indexes all 683 priced continuations and reconstructs the primary differences directly. recognition.json contains the histories and scores, summary.json includes group sizes at each horizon. The first attempt expected an explicit FEN on the opposing half of each timeline. Only Product calls carry this field. We now replay opponent UCI moves for legality and check the following Product FEN. The source checksums are embedded in join.py. No changes to archived input files.
