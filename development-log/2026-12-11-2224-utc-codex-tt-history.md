# Codex TT history in games 86 and 283

Matched replays in game 86 recovered the in-window score after restoring
both watched entries to their ordinary values. Game 283 recovered its
draw score from either the two watched entries or the rest of the
isolated table. Ablations distinguish hash-move priority, TT cutoff,
singular-test side effects and the application of extensions.
[Matched replay, ablations and raw slot history](../research/experiments/codex/search-scaling/TT-HISTORY.md).

A broad shallow-bound confirmation recovered none of the five diagnostic
root choices and raised aggregate nodes by 29.1%. A capped private
iterative recheck seeded from ordinary search recovered `Rxe5` at 0 in
game 283 with 73,851 extra nodes. The other ten choices held and aggregate
nodes rose 9.1%. The tactical filter was chosen from game 283. Its next
test is a held-out, deadline-bound screen that preserves game history.
