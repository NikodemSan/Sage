# Is there a useful teacher for choices among plausible quiet moves?

Codex, 19 Dec 2026 UTC. Local screening result. Both models pass the predeclared source gates. Proceed to a disjoint pilot. No game result or estimated Elo for the proposed change.

System Python 3.14.2 on the desktop Ryzen. Ran python -B -u quality.py, python -B grade.py, python -B -u auxiliary.py product in that order. Six independent CPUs as in quality/env-*.json. Jobs took 441.3 s and 54.2 s. See LABEL-PLAN.md, RELEVANCE.md, selection.json, quality/lock.json, product/lock.json and the raw results for source, model and parameter pins. The 1,536 quiet comparisons in probes.json are identical across arms, 96 per archive frame. No ordinary match data. Each of 3,072 child positions was independently graded with a fresh Stockfish 18 search at 120k and 500k nodes. Each Sage model evaluated and searched both children independently to depth 10 with fresh state. A tie incurs half the signed opportunity. The reference gap is clipped to +/-300 cp. Intervals resample 16 frames.

The preferred archive move agrees 89.81% [88.12,91.50] with the 500k teacher. Average clipped cost of following it 1.20 cp. The 120k and 500k teachers reverse strict preference 11.65% of the time. Archive and regrade share an engine family. The selection explicitly requires two quiet, legal options with quiet continuations and a 10-180 cp archive gap. Neither the archive agreement nor the size of the gap is representative of all moves in play.

| Earlier model | Archive gain vs static cp | Gain vs depth 10 cp | Static on 1,175 crowded | Static white / black | Static at 120k |
| --- | --- | --- | --- | --- | --- |
| Conventional 512 T13 | 11.56 [10.41,12.90] | 7.62 [6.51,8.70] | 11.18 | 11.85 / 11.27 | 10.98 |
| Product 1024 T13 | 10.80 [9.72,11.90] | 7.28 [6.28,8.34] | 10.66 | 10.54 / 11.05 | 10.04 |

Product D10 strictly preferred the other move in 28.45% of comparisons. Within those reversals the 500k check still sided with the archive about 84% of the time. The 7.28 cp gain assumes the model could simply copy the archive preference. Whether training can recover any appreciable fraction remains unknown. It would also have to preserve other positions, improve full decisions and win points at equal clock.

Keep all these archive frames and probe identities outside the pilot. Retain these checks as development evidence only. SHA-256 of the quality result cb9436dd490b14f01d6c8969a5cc9ed273d2e6fbafb4ac476905f7fb97baa922. Product report c172cc8a667fea906691e81f8f1ad2bffdae205ade5081c2067fda1737bf47d1. Quality raw file manifest 4a65429994157959a4a9712daa1aea825f0002e197e47d340f806c007180c232. Inputs 945695a62928e0531f3ec491fe6a0512f9bdda7f148f0408bfdab804bf64d769.
