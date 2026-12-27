# Does Numba need to manage the lifetime of Sage's preallocated search arrays?

Codex, Ryzen 5 5600XT, 27 December 2026 UTC. This test is independent of the network. Use the unmodified successful playing build from the [competition-clock decision](../product-dense-confirm-20261227/MATCH.md), or Product 1024 T13 if no replacement qualifies. Change only the fixed-signature decorator in zboard.py.

## Reason

Python holds the board, histories, accumulator stack, move buffers and transposition table for the entire synchronous search. The functions decorated with fixed receive these arrays, work with views and return scalars or None. They neither create new arrays nor transfer ownership. Sage already uses non-atomic operations to reduce the [Numba runtime's reference-count cost](https://numba.readthedocs.io/en/stable/developer/numba-runtime.html). A small per-call cost can still matter inside recursive move search. Opt out of NRT handling on this restricted group by passing the compiler option _nrt=False. Leave the clock's Python transition alone. This is an internal compiler option, so compatibility, numerical parity, real speed and startup are all open questions. No binary is shipped. Retest or drop the option if an affected function ever allocates or returns an array.

## Test and decision

Restore the [two possible parent packages](../product-dense-match-20261227/MATCH.md), the [timing harness](../product-dense-20261226/REPLAY.md) and net4-product-quiet-live/cases.json in the same directory tree. Python 3.12.10, Numba 0.61.2, NumPy 2.2.6, chess 1.11.2. From a fresh sibling net4-product-borrowed with these sources run python -B compare.py run NAME using dense or product. The local timing code uses play.py, resource_lane.py, build.py and cold.py from net4-product-dense. Use python -B compare.py result on copied measurements in a fresh directory without result.json to recount.

- Empty-cache imports and full tables on logical CPU 10, followed by a fresh warm-cache process per arm on six separate physical cores. One worker active per core. First player alternates by core then reverses. Same 328 depth-14 histories and 128 MiB TT as before, one paired measurement, no training or matches concurrently.
- Require no errors, exact agreement throughout all iterations on moves, scores and node counts, under 30 s trial startup, under 2 GB peak and below 50 MB deployed. If the private compiler switch is incompatible, preserve the error. No speed claim from partial results.
- Compare wall time by geometric mean of control divided by trial with a paired percentile interval over 20,000 whole-history resamples, seed 27122642. Proceed to direct games for a gain of at least 8%, lower bound over 4% and aggregate CPU gain over 4%. If a single cold start saves at least 3 s without slowing search by over 0.5%, keep it as a startup option. The startup observation is only a lead. Do not promote without competition-clock evidence or change the shared pin.

A worthwhile gain could help pay for more ambitious evaluation or search policies even if a standalone speed change struggles to win additional games against a similarly strong opponent.
