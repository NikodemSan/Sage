# Contributing

[Back to the index](README.md) · [Testing](testing.md)

Read [AGENTS.md](../../AGENTS.md) first. In short: keep work on a task branch,
record what you tried including failures, do not publish or merge without
permission, both humans agree before the shared baseline changes, and put no
private information in this public repository.

## Before you start

1. Note the source commit and the weights SHA-256.
2. Run `python -B testing/check_sage6.py` on the untouched checkout.
3. Keep a second untouched copy to play against.
4. Decide the openings, clock and pass mark before testing.

## Change a setting

To try a value once without editing files:

```sh
SAGE_PARAMS="SE_MARGIN=3" python -B -c "import agent, chess; print(agent.get_move(chess.STARTING_FEN, 10000))"
```

Do not use `SAGE_PARAMS` for an A/B match: `match.py` gives one environment to
both engines. Copy the package to a second folder and edit **its** `params.json`.

To adopt a value: edit `params.json`, then follow [What to run](#what-to-run).

## Add a search idea behind a switch

1. Add `MYIDEA=0` to `PARAMS` in [zsearch.py](../../zsearch.py#L108). Zero must
   mean "behaves exactly as before".
2. Write the code as `if MYIDEA and ...:`. Compiled constants that are 0 remove
   the branch.
3. Do not add a second recursive call to `negamax` or `qsearch`; reuse the
   existing call site. Each extra one adds compile time against the 30 s limit.
4. Use a `no`/`yes` runtime boolean, never a literal `True`/`False`, for boolean
   arguments of the recursion.
5. Put new tables in `WORK_DTYPE`, clear them in
   [new_game](../../zengine.py#L149), and count the memory.
6. With the switch at 0, the search traces must still match. `check_sage6.py`
   stops at the first changed file hash before it reaches them, so update that
   file's hash in your branch's `provenance.json` first.
7. Match switch-on against switch-off. Then, if promising, at 120+0.5 from level
   openings.
8. Record the result, pass or fail.

## Swap a network

The code and weights must agree on the shape.

1. [netconfig.py](../../netconfig.py): `H`, `N`, `SUB`, `VARIANT`, `ROWS`,
   `AROWS`, `BYTE`, `GATE` and the `CONTRACT` string.
2. The `weights.npz` needs `w1`, `b1`, `w2`, `b2`, `projection`, `offset`,
   `final` and a `contract` string equal to `CONTRACT`
   ([load_nnue](../../zengine.py#L76)). Present shapes: `w1` (8833, 1024) int16,
   `b1` (1024,), `w2` (8200,), `projection` (8, 8, 1024) int8, `offset` (8, 8),
   `final` (8, 8).
3. Let the range checks in [zpaired.pack](../../zpaired.py#L24) and
   [zdense.pack](../../zdense.py#L51) pass; do not remove them.
4. Keep it your own training: the [rules](../../research/competition/rules.md)
   forbid starting from a published chess network.
5. Check incremental against full evaluation on many positions, including king
   region changes, castling, en passant and promotions; and the scalar path
   (`SAGE_PLAIN=1`) against the vector path.
6. Check the package stays under 50 MB and measure cold start-up.
7. Play it. A better validation error is not evidence of strength.

The shape constants also appear in `check_sage6.py`, which expects (8833, 1024).

## What to run

| Change | Run |
| --- | --- |
| Documentation only | links and figures |
| Speed only, same behaviour | update file hashes; `check_sage6.py` traces must be identical; then time it |
| Behaviour (search, evaluation, parameters) | match evidence; new traces; new hashes |
| Network or files added | all of the above, plus package size and start-up |

After an intended change to behaviour:

1. `python -B testing/check_sage6.py --write .` rebuilds the traces from the given
   player folder. Do this only after you have decided the new behaviour is
   correct, because it overwrites the reference.
2. Update `file_sha256` (and `weights_sha256`) and the description in
   `provenance.json`. Both the check and the packager fail on any mismatch.
3. A new packaged file must also be added to `ENGINE` in
   [package_engine.py](../../testing/package_engine.py).

For a new candidate, consider writing its own check and traces rather than
replacing Sage 6's.

## Common traps

Found in the code and records:

| Trap | Detail |
| --- | --- |
| Defaults are not the settings | Six features are 0 in code and on in `params.json` |
| Misspelt parameter | Silently ignored, in the file or in `SAGE_PARAMS` |
| Integer parameters | A decimal value is cut to an integer |
| Changing a value at run time | No effect: values are compiled in |
| `SAGE_STAGE3_CORRECTIONS` | Controls dead-material draws, not correction history |
| `CACHE_CHAINS`, `STAGED_TT` | Reported, but change nothing |
| `SI_ROOT_DEPTH` | Counts root moves started, not a depth |
| Increment | The engine always assumes 500 ms; test harnesses must handle other clocks |
| Game history | Tablebase and low-clock moves are not recorded; call `new_game()` between local games |
| Numba warm start | A cached or warm process hides the real start-up time; measure a cold one |
| Busy machine | An import that took about 23 s alone once took 53 s during other work (recorded for Sage 4) |
| Fast-clock optimism | Gains at 10+0.1 have shrunk or reversed at 120+0.5 |
| Elo from UHO | Larger than on level openings |
| Stale build label | `agent.py` still prints `sage6-candidate-20261231`; the files were kept byte for byte as tested |
| Early stopping | Stopping a match when it looks good inflates the result |

## Open before anyone submits this build

From the [promotion entry](../../development-log/2026-12-31-1200-utc-claude-sage6-main.md):
a run on the competition's EPYC 9V74 (start-up time is the main thing to check),
and more 120 s + 0.5 s games of this exact build.
