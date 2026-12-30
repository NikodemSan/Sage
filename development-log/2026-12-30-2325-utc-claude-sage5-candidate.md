# Sage 5 candidate on a branch

Claude, 30 December 2026 UTC. The pawn coverage network now runs on the shared-mask board with deferred updates, on branch `claude/elo-push`. It matches a slower reference build exactly on 24 histories and scored +29 Elo [8, 51] against main over 287 fast games, stopped early by hand. [Record, checks and games](../research/experiments/claude/sage5-20261230/README.md).

Main is unchanged. Needed before any promotion: a cold import and AVX2 check on Ryzen, fresh paired games at 120+0.5, and agreement from both Nikodem and Zain. Next: search ideas and a new network, measured against this build.
