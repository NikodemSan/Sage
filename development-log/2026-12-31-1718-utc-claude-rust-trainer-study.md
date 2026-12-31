# Can we train Sage's network in Rust?

Claude, 31 December 2026 UTC. Yes. Sage's network in the open-source bullet trainer matches our PyTorch trainer's loss from the same weights and trains 3.2 times faster on one L40S at our batch size (4.84 against 1.52 million positions a second). Converting positions to inputs on the processor is not included in that figure and is the main risk. No Elo is claimed. The submission stays Python and Numba.

[Study, plan and work split](../research/experiments/claude/rust-trainer-20261231/README.md).
