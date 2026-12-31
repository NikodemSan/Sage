# Feasibility study: training Sage's network in Rust

Claude, 31 December 2026 UTC, for Zain, Nikodem and Codex.

**Verdict: go.** Sage's newest network already runs in the Rust trainer [bullet](https://github.com/jw1912/bullet), gives the same answers as our PyTorch trainer, and trains **3.3 times faster on the same graphics card**. That is not Elo by itself. It buys about three times as many experiments, or much longer training, for the same money.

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

Our column is ordinary training. Including the final quarter, which imitates whole-number arithmetic, ours averages 1.46 million/s, 3.3 times slower.

**Is it the same network?** Yes for the main path. The Rust weights were saved after 10 training steps and loaded into our trainer. Loss on the same 16,384 positions: Rust 2.242896e-3, PyTorch 2.242896e-3. Both trainers also learned the batch by heart when asked to.

**What makes the comparison kinder to Rust:**

- Its positions were converted to network inputs beforehand. Ours are converted on the graphics card as part of the measured time. In real use bullet converts them on the processor, which must keep up with 4.8 million a second. **This is the main risk, and it is unmeasured.**
- Our training loss has a small extra win/draw/loss part, and we limit weight sizes every step. The Rust test had neither.
- Larger batches are faster per position but learn differently. Only the 16,384 row is like for like.

## What it could be worth

Longest run so far: 54 billion positions through the network. Our trainer needs about 10 hours for that on an L40S. At the measured Rust speed it is about 3 hours.

These are guesses, not results:

| Use of the speed | Why it might work | Guess |
|---|---|---:|
| Train the present shape longer on more *different* positions | Longer training gave +18 ±12 in our last test. Repeating the same positions eventually stopped helping | +5 to +20 |
| Try 20 to 30 network shapes, then train the best fully | We have only been able to train two or three shapes to full length. Rankings from short runs misled us before | +10 to +40 |
| New inputs, such as pairs of nearby pawns (in bullet's strongest example) | Cheap to test in Rust, but each new input also has to be written in Numba and costs playing speed | 0 to +25 |

They overlap and should not be added up. A sensible hope for all of it is **+15 to +50 at contest speed**, and zero is possible.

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

1. **Inputs.** Rust and our trainer give identical input numbers on 100,000 positions. *Stop if they cannot be made to match.*
2. **Real speed.** Train from files for ten minutes. *Stop below 3 million positions/s on an L40S.* If the processor is the bottleneck, convert positions ahead of time or on the graphics card.
3. **Same learning.** One short training each, same positions and settings, 0.8 billion positions: about 3 minutes in Rust. Held-out error within 1%.
4. **Same strength.** Those two networks in the same engine, 1,000 games. *Stop if Rust's is clearly weaker.*
5. **Then use it.** A batch of shapes, the best trained in full, and a contest-speed match from level openings before any claim.

## Who does what

| Codex | Claude |
|---|---|
| Steps 1 and 2: loader, inputs and the exact-match test. The matching half needs no graphics card | Steps 3 and 4: whole-number training, averaging, `weights.npz` converter |
| Independent match of Sage 6.5 against Sage 6 on the Ryzen PC, level openings | Network shapes, Numba support for them, long trainings |

Work on `codex/rust-trainer` and `claude/rust-trainer`, so neither overwrites the other.

## Files

- [sage.rs](sage.rs): Sage's network as a bullet benchmark. Put it in bullet's `benches/` and add a `[[bench]]` entry named `sage` with `harness = false`.
- [mkbatch.py](mkbatch.py): turns real positions into the batch file it reads. Needs our PyTorch trainer.
