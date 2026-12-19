# Sibling comparison pilot

Codex, 19 December 2026 UTC. Conditional preparation only. The question is whether learning score differences between two plausible quiet moves improves decisions by Product 1024 without adding evaluation cost. Pair ordering in archival analysis can be wrong. The archive has to beat both deployed evaluations and both depth-10 searches on a preselected probe set first. A completed source pilot measures neither strength nor conversion to better decisions. Independent paired games remain necessary.

## Fixed design

Additional exclusion fixed before grading or extraction. Protect the full net4-product-validation audit of TWIC 1603 and 1604, including excluded and rejected positions. The new balanced panel is for an independent test of the existing Product model. Require the verified panel digests and counts before any extraction. Do not use trial results in selecting data.

Use the [CC0 Lichess analysis archive](https://database.lichess.org/#evals) from 2 December, 22,553,228,074 compressed bytes, ETag `"6b0fc34a-54046f32a"`. Source and survey pins live in policy.py. Use no trained weights during extraction. Both `../net4-sibling-labels/quality/result.json` and `product/result.json` must satisfy all seven predeclared criteria in LABEL-PLAN.md and RELEVANCE.md, including positive gains against search. The selection contains 1,536 pairs. The plan excludes the entire 8 MiB prefix, every intersecting frame, all 16 survey frames, and every selected parent and child identity.

Seed 19122603 divides the file into 256 equal compressed-byte strata. Select a random eligible interior byte in the middle half of each, choosing one holdout per successive group of 16 strata before any labels. Exclude the boundary zones in policy.py. Keep the entire compressed frame containing the byte. This approximates a diverse source by byte location. It does not sample uniformly from the universe of positions or guarantee independence between games. Discard the first and last split segments of each frame to avoid partial records. About 2.3 GB successful payload expected, capped at 3 GiB per invocation and for selected archives. Interrupted transfers and network retries can cost additional bytes. Save source metadata, frame checksums, compressed bytes and per-frame extraction counts locally.

Use format.py's deepest MultiPV criterion, numeric scores, depth at least 18, at least 100 knodes, absolute scores at most 300 cp and strict 10 to 180 cp gap. Require at least seven men, legal distinct quiet moves from a parent out of check, both children out of check, and a legal quiet reply for each. Promotions and captures fail. Parent counters start at 0 and 1. Use both parent colors. Reproduce all 1,536 probes and every competitive candidate of survey frame 6 against the original FEN-based extractor before any HTTP requests. Cross-check eight eligible pairs per new frame independently.

Use the 64-bit position key from net4-scale812/thin.cpp for placement and side to move, ignoring castling rights, en passant and clocks, with all three roles compared. Equal keys are conservatively treated as collisions. Quarantine the original 262,144 validation positions, 837 external positions, probe identities, Stage1 picks, 720 common roots with all proposed choices and iteration leaders, depth roots and leaders, frontier parents and children, and fast, clock, confirmation and transfer opening audits including prior exclusions. The holdout also excludes every parent or child key appearing in the original 811,597,824 training keys. Scan the 288 pinned .keys files one by one, with a low-bit filter followed by exact 64-bit comparison. Reserve all raw holdout identities from training, even ones dropped from the metric. Within each split retain a row only if all three keys are first appearances among eligible rows ordered by frame and line. Shuffle once with NumPy default_rng using the seed for train and seed plus one for holdout.

Previous model training cannot be undone. Reuse of engine-game training identities on the new training side is allowed. Collision exclusions apply to known exact board placement plus side. Similar positions, related human games and shared underlying teacher errors remain possible. Qualify every comparison accordingly. Keep raw records and private paths local.

## Operator commands

Use the existing net4-data-rebuild training venv, Python 3.12. Run from this isolated folder. No new packages or services. Commands below in PowerShell.

```
$py = '../net4-data-rebuild/.venv/Scripts/python.exe'
& $py -B smoke.py
& $py -B build.py plan
& $py -B -u build.py run
& $py -B build.py pause
& $py -B -u build.py resume
& $py -B build.py verify
```

Smoke and plan are offline. Run or resume only after the quality gates and when the desktop can spare all six physical cores. Defaults are six below-normal extraction workers on even CPU IDs and two bounded HTTP workers. Use --workers and --connections to lower load before launch. Keep the job separate from timed play. Pause requests stop scheduling and finish in-flight work. A process lock prevents concurrent writers. Resume reuses validated archives, per-frame arrays and 12-shard overlap checkpoints. A missing manifest means no training is allowed. A changed pin, failed checksum, failed label condition or missing input stops the job. Verify never starts extraction or downloads. Processing each split and its deduplication in RAM should fit the 16 GiB desktop. The job checks RAM and disk before starting and before final assembly.

## Consumer contract

`pilot/manifest.json` with schema 1 and complete true commits results last. Each of arrays.train and arrays.holdout has path, rows and sha256, with nested keys and source metadata in the same format. Paths are relative to pilot/. Load arrays read-only using `np.load(path, mmap_mode='r', allow_pickle=False)`. Layout is contiguous little-endian int16 [pairs,2,36]. Columns 0 through 31 are sorted numeric piece codes, pad 768. Piece code equals 64 times (piece type minus one plus six for Black) plus square, a1=0. Column 32 is the raw child side-to-move centipawn score, without the binpack conversion. Column 33 is child halfmove (0 or 1). Column 34 packs white king square plus 256 times black king square. Column 35 is 1 for Black to move, 0 otherwise. The first child is preferred by the parent, so second score minus first is 10 to 180 cp. There is no game result field.

The corresponding .keys.npy arrays are uint64 [pairs,3] ordered parent, first child, second child. The .source.npy arrays are uint32 [pairs,2] with frame ID and the original interior index from `plain.split(b'\n')[index]`. Use the 16 frame IDs for grouped uncertainty. `protected.keys.npy` is a sorted uint64 vector for independent replay exclusions. `sources.json` records provenance, `overlap.json` records blocked identities by source with parent and child counts and `prior/` records raw holdout matches against the 812M corpus. Preserve negative outcomes. Training, packaging and match decisions remain separate.
