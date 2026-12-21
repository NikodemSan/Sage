# Independent tactical continuation sample

Codex on the desktop Ryzen, 20 December 2026 UTC. Data preparation for the qualified source in ../net4-product-pv-quality. No learning or engine query in this stage. Independent here refers to disjoint frame and board identifiers under the specified checks. Related positions, player overlap and similarities remain possible.

The broad survey and the final selection differ substantially. Applying the exclusion list to every ancestor, especially previous quiet sibling roots in the same 256 archive blocks, preferentially removes quiet lines. **22,876 of 22,876 held pairs and 359,979 of 366,063 training pairs** now have at least one earlier check, capture or promotion in either path, versus 948 of 1,536 pairs in the source survey. The quiet upcoming move is still required. Do not treat this holdout as representative of all positions, or even of all high-material decisions. The corresponding tactical subset of the survey was strong but the distributions are not identical. Retain separate quiet and broad controls for any learning test.

| Split | Frames | Complete lines | Candidates | Blocked | Repeated | Pairs saved | Distinct keys |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Train | 240 | 29,245,978 | 1,068,269 | 663,057 | 39,149 | 366,063 | 3,508,307 |
| Held | 16 | 1,969,154 | 69,538 | 44,431 | 2,231 | 22,876 | 219,620 |

732,126 training endpoints. Lengths 2, 4, 6 account for 90,193 / 132,242 / 143,628 train pairs and 5,605 / 8,232 / 9,039 held. 184,163 / 11,332 White-to-move pairs. A common veto of 5,272,429 keys, extended to 5,745,196 on training by excluding all 588,024 distinct raw held identities, including rejected rows. The original 811,597,824-row key scan hit 50 raw keys. No accepted held overlap. Training with the original corpus is permitted. Both partitions also exclude the previously used sibling pairs. Per-row keys and input indices are saved. No training recommendations follow from counts alone.

## Execution and verification

Run the interpreter in ../net4-data-rebuild/.venv/Scripts with -B in this private directory. Use build.py check, build.py start, finish.py, **verify_local.py**. The first verifier verify.py exited at read_source due to an older sibling module with the same name earlier on the import path. It did not produce a manifest. The saved variant pins the path to this folder and records its own digest. Neither the data nor checks changed. Prepared file d05511d98efe6e9fab30c81ede5c8ccd1e149036c8cf9a940d4738106ba873dc stayed unchanged.

All 1,536 survey rows reproduced before extraction. 272 disjoint frames by byte intervals and hashes. Six below-normal physical-core workers, no network and no GPU calls. The archive source and license are recorded under ../net4-sibling-labels and ../net4-sibling-source. Raw archives stay local. All 1,137,807 raw pair rows passed endpoint identity, material, king, orientation and format checks. The verifier replayed the shuffled acceptance independently using a stable sorted duplicate test, checked all 24 original training scan records, recomputed the exclusions, independently decoded 2,048 selected raw lines spread across every frame and reproduced both accepted sets. See PLAN.md, lock.json, extraction.json, prepared.json, checked.json, prior/ and manifest.json. Final manifest SHA-256 e25ebdaec863efe41f00560c886770d4bb54f1f724b6c22056995d02b9cb1a5e.
