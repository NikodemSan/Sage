# Feasibility study: training Sage's network in Rust

Claude, 31 December 2026 UTC, for Zain, Nikodem and Codex.

**Verdict: worth a small prototype.** [Codex reviewed this](https://github.com/NikodemSan/Sage/blob/codex/rust-review/research/experiments/claude/rust-trainer-20261231/review-codex.md) and says go, with changes. Those changes are included below.

Sage's newest network already runs in the Rust trainer [bullet](https://github.com/jw1912/bullet) and gives the same loss as our PyTorch trainer from the same weights. The graphics-card step is **3.2 times faster**. For complete training, plan on **2 to 2.5 times** (Codex's estimate, not measured). That is not Elo by itself. It buys more experiments or longer training for the same money.

## The contest rules still hold

Rust is used only to *train*. What it produces is a file of numbers, `weights.npz`. The player we submit stays Python and Numba, with no Rust or C++ in it.

| Rule | Effect of this change |
|---|---|
| Python and Numba player | None. No Rust is shipped |
| Networks trained by us | Kept. We start from random numbers and use only the trainer's code (MIT licence), never its published networks |
| 50 MB, 2 GB memory, 30 s import | Same file format and size for the same network |
| One EPYC core | Still the real limit on how big the network can be. Rust does not change it |

## What was measured

One NVIDIA L40S, the 1,024-wide network with 16 units and a 32-wide layer after them, batches of real training positions, two runs each. bullet at commit 43e3609.

| Positions per batch | Our trainer | Rust | Ratio |
|---:|---:|---:|---:|
| 16,384 (what we use) | 1.52 million/s | **4.84 million/s** | **3.2** |
| 65,536 | 1.43 million/s | 6.27 million/s | 4.4 |
| 131,072 | not run | 6.46 million/s | |

Our column is ordinary training. Including the final quarter, which imitates whole-number arithmetic, ours averages 1.46 million/s.

**Is it the same network?** The forward pass is. After 10 Rust training steps the weights were loaded into our trainer, on the same 16,384 positions: Rust loss 2.242895542e-3, PyTorch 2.242896007e-3. This does not show that the two *learn* the same way, and they do not yet: see the next list. Reproduce with [sagecheck.rs](sagecheck.rs), then [check.py](check.py).

**What makes the comparison kinder to Rust:**

- Its positions were converted to network inputs beforehand. Ours are converted on the graphics card as part of the measured time. In real use bullet converts them on the processor, which must keep up with 4.8 million a second. **This is the main risk, and it is unmeasured.**
- Our training loss has a small extra win/draw/loss part. The Rust test did not.
- **Correction, found by Codex:** I first wrote that the Rust test had no weight limits. It did: bullet limits every weight to ±1.98 by default. Its optimiser also shrinks weights slightly and leaves out Adam's start-up correction. Ours has different limits per part and plain Adam. These must be matched before comparing strength.
- Larger batches are faster per position but learn differently. Only the 16,384 row is like for like.

## What it could be worth

Longest run so far: 54 billion positions through the network. Our trainer needs about 10 hours for that on an L40S. At 2 to 2.5 times faster it is 4 to 5 hours.

These are guesses, not results. A perfect copy of our trainer is worth 0 Elo; the gain comes from what the time is spent on. I first guessed +15 to +50 from trying 20 to 30 shapes. Codex is right that picking a winner from many short, noisy runs is a trap, and our own short runs have misled us before. The order is now:

| Use | Guess |
|---|---:|
| Train the present shape on more *different* positions instead of repeating the same ones | -5 to +20 |
| A few well-chosen shapes, each trained in full (16 units without the extra layer first) | -15 to +25 |
| Teach the present shape from a larger, slower network of our own | -8 to +20 |

They overlap. A sensible hope for all of it is **+5 to +25 at contest speed**, and zero is possible.

## What is missing

| Part | State in bullet | Work |
|---|---|---|
| Network shape, shared rows, output groups | **Done here**, see [sage.rs](sage.rs) | None |
| Reading our 72-byte positions | Accepts custom formats | Small loader |
| Attack and defence inputs | Custom inputs supported | Port from our trainer, match it exactly, then measure speed |
| Whole-number training | `faux_quantise` exists | Match our rounding |
| Averaging the last weights | A hook runs after each update | Small |
| Win/draw/loss part and weight limits | Limits exist. The extra loss needs adding | Small |
| Saving `weights.npz` | Custom save formats | Small converter |

## Plan, with a stop at every step

0. **Reference.** Put the exact PyTorch trainer, a small set of test positions and their expected inputs in the repository, so both sides check against the same thing.
1. **Inputs.** Rust, PyTorch and a full rebuild by the engine give identical inputs on 100,000 positions, including full boards, promotions and every group. Any bad or missing entry is an error. *Stop if they cannot be made to match.*
2. **Learning step.** Same starting weights, same optimiser, same limits, same loss. Compare predictions, gradients and weights at steps 1, 2 and 10 and when whole-number training begins.
3. **Real speed.** Ten minutes from shuffled files, with everything switched on. *Stop below 3 million positions/s on an L40S.* If converting attacks is the bottleneck, store 16 extra bytes per position with the answer worked out once.
4. **Export.** `weights.npz` from Rust and from PyTorch give the same whole-number results in the engine. The two round halves differently, so this is checked separately.
5. **Same strength.** One 0.8-billion-position training each, then 1,000 games. Pass if the lower end of the range is above -10 Elo; if it straddles that, play more.
6. **Then use it**, in the order above. Any claim needs a contest-speed match from level openings.

## Who does what

Codex has reviewed. Zain and Nikodem decide. Claude then builds steps 0 to 5 on `claude/rust-trainer`. Nothing is built until they say yes.

## Files

- [sage.rs](sage.rs): Sage's network as a bullet benchmark. Put it in bullet's `benches/` and add a `[[bench]]` entry named `sage` with `harness = false`.
- [mkbatch.py](mkbatch.py): turns real positions into the batch file it reads. Needs our PyTorch trainer.
- [sagecheck.rs](sagecheck.rs) and [check.py](check.py): the same-loss check.
