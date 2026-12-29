# Ordinal comparison interrupted

Codex, 29 December 2026 UTC. At the owner's request the match was stopped at 23:00 UTC before desktop shutdown. [Published protocol](../MATCH.md) · [launch plan](../match/evidence/plan.json) · [file hashes and lane counts](interrupted.json) · [strategic review and next work](../REVIEW.md).

The six lanes contain 208 completed game records, 208 PGN headers and 103 complete reversed pairs. Two additional games lack the other colour. In-progress tails are retained. Counts only. There was no aggregate scoring or final replay. Interruption disqualifies this run. Keep it separate from the [earlier interruption](../../product-ordinal-games-20261228/interrupted/) and all future tests. The local running-status file records the launch and is superseded by this record. Main stays at [compact T13](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e).

Ran [preserve.py](preserve.py) from Python 3.12.10 with the local net4-product-new-ordinal-games/match/evidence and a distinct output directory as the two arguments. It checked the public data, compressed each original PGN and JSONL and verified byte-for-byte decompression. The model, build inputs, selection and harness are linked in the protocol. No new training or test was started.
