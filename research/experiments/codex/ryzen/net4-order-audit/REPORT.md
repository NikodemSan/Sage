# Net 4 internal move ordering

Codex, 14 December 2026 UTC. **Verified local diagnostic, inconclusive for speed and playing strength.** Keep the pin. Retire the broad history reweighting idea for this workload. Preserve the tactical signal. Skip a standalone first-quiet exchange-order patch and strength match. The likely margin after costs is small and uncertain.

## What was measured

[Initial plan](PLAN.md) · [Validation](validation.json) · [Census and models](summary.json) · [Exploratory ablations](followup.json) · [Matched replay](matched/summary.json) · [Scan costs](matched/cost/summary.json) · [Disagreements](overlap.json)

Sage EPYC 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 with default parameters, Net 4 SHA-256 e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6. Windows Ryzen 5 5600XT, six single-thread processes on CPUs 0/2/4/6/8/10. Python 3.14.2, Numba 0.64.0, NumPy 2.4.3, chess 1.11.2. No changed shared engine or deployment. Instrumentation memory and import costs are excluded from performance claims.

The [published Ryzen archive](https://github.com/NikodemSan/Sage/tree/5181594/research/experiments/codex/ryzen) supplies pin histories and the first recorded pin pass for net4-reply-time and net4-quiet-time. TWIC 1600 positions are from human games with both players rated at least 2250 in the first set. Each set has 144 different games. They were used in other studies. These trees represent fixed-work Sage searches of real positions, not a random sample of competition play. We retained the original prefixes and primed three recent decisions to depth 8. Stop at the final completed depth within 400,000 archived nodes per position. No rescue or clock stops. All 2,400 and 2,477 completed iterations in the two sets matched archived moves, scores, depths and node counts. The first set also matched all 432 archived prime records. The second archive lacks individual prime results. We preserved the regenerated primes.

## Opportunity and prediction

The first 45,733,830 nodes contained 13,822,772 completed internal main move loops outside excluded searches. Of 7,941,088 move-loop beta cutoffs, 85.06% occurred on the first searched legal move. A cutoff means that the search has enough evidence to stop considering siblings. Earlier sibling work can still help later searches through the TT and history. In non-PV, noncheck nodes at effective depths 1–5, the union of work after reaching non-TT quiets and before a quiet cutoff covered 3,038,018 nodes (6.64%). Intervals are merged per position to avoid counting shared descendants twice. This is exposure only. Other categories can overlap.

At 51,468 of 6,540,793 eligible nodes we independently searched up to four legal quiets from identical state before quiet pruning. Each got its full nominal depth with the original null window and ordinary descendants. Copy-on-probe arrays and a reversible TT journal isolate the alternatives. On the first case per lane, hashes of the final TT, history and search state agreed with probes disabled. Natural unpruned first moves matched all 29,772 applicable cutoff outcomes and all 8,301 corresponding first-cut child node counts. There were 205,783 legal probes. Five sets had fewer than two legal quiets. Moves outside the shortlist remain unmeasured.

The 83 development positions and 61 validation positions have disjoint ECO prefix groups (letter plus tens digit). Fixed ridge logistic fits use development only. The group split was frozen before collection. Detailed features were coded during collection. Bootstrap intervals resample the 14 held-out groups 5,000 times, with no multiplicity adjustment. Individual nodes are correlated.

| Ranking on 21,010 held-out sets | First choice cuts | Isolated work saved vs picker |
|---|---:|---:|
| Uniform choice, expectation | 12.41% | unmeasured |
| History sum alone | 18.57% | -0.68% |
| Existing picker | 19.80% | 0 |
| Refit existing cues | 20.30% | 0.50% |
| Add longer context, piece and geometry | 20.40% | 0.62% |
| Add attacked squares | 20.85% | 0.87% |
| Add check and static exchange evaluation (SEE) | 22.28% | 1.76% |
| Best available with hindsight | 28.89% | 8.39% |

The full model cleared the diagnostic gate with +2.48 percentage points (95% interval +2.09 to +2.83). Counting isolated children through cutoff or exhaustion gave identical capped and uncapped totals in the held-out set. Neither counts predictor runtime, ordinary move pruning or shared sibling learning. The tactics model requires expensive features including a check after making the move. Removing its SEE term without refitting reduced the gain to +0.47 points. Removing the check term left +1.91. These are exploratory ablations.

In the 11,544 held-out sets without a prior legal sibling, 1,837 first moves failed SEE(0) and only 41 cut immediately. Trying the first SEE-passing quiet instead gained 225 and lost 21 first cutoffs. It improved this rate in all 14 groups. After any prior legal sibling, the gain was only 0.34 points. Sage already uses SEE to prune later quiets.

## Can the signal pay for itself?

[Matched plan](matched/PLAN.md) · [Cost plan](matched/cost/PLAN.md)

On the second 46,213,340 nodes, the first pick was an eligible quiet 4,383,964 times. Of 778,539 SEE failures, 565,464 had a legal first move and a legal replacement at the first SEE pass among the next three consecutive quiet picks. The narrower rule requires picker index zero. It was chosen after the initial analysis. It does not test the full predictor.

In 35,557 sampled opportunities the unmodified fork matched live score, legal count and work exactly. The other fork swapped the selected quiet to the front once, retaining its score and allowing normal pruning, reductions, re-searches and TT effects inside the loop. No changes propagated into live play. Work fell from 229,677 to 210,585 child nodes (8.31%). Depths 1–2 contributed 16,561 of the 19,092 saved. Immediate cutoffs rose from 1,184 to 5,662. Overall 1,146 loops gained a cutoff and 411 lost one. Neither change proves a better bound. Where the cutoff decision agreed, the sum saved was 20,699 nodes. Matched score cases saved 19,596.

Scaling by the 1/16 sampling probability gives 0.66% of all nodes (42-group bootstrap interval 0.60–0.72%). Nested effects can overlap. Costs per node differ, and recursive deployment can change later iterations. This extrapolation cannot establish actual runtime or Elo.

The first 48 second-set games had an estimated 0.665% work opportunity. In 288 fixed-output searches, a scan without reordering cost 0.59% wall time (paired position bootstrap interval -0.37 to +1.48%). Eight repeated scans averaged 0.53% per scan (0.37 to 0.69%). The corresponding process CPU estimates were 0.40% and 0.51%. Repeats change cache and branch behaviour. The control shares the eligibility gate. Counts matched exactly. Actual legal checks and promotion were omitted. This leaves little demonstrated margin. Subtracting these rates cannot predict the net result of shipping a patch.

## Higher-value follow-up

In the first set, 622 of 15,092 held-out loops ending below beta had a top-four isolated quiet reaching beta. This occurred across all 61 validation positions, compared with 935 of 21,247 in development. Of those 622, 498 had no cutoff on the first isolated quiet, 150 had no non-TT quiet searched normally and 124 occurred at depths 3–5. These groups overlap. For the 150 with no quiet tried, the recorded state implies the move-count threshold was already reached in 101 and the futility threshold in the other 49. These are reconstructions, not individually logged skip reasons.

Next trace which disagreements survive deeper verification and propagate to the actual move at equal work. Separate changed sibling state, pruning and reductions through one-at-a-time matched interventions. Include correct decisions and measure damage as well as recoveries. Require evidence of a predictable effect on unseen game decisions before proposing a selective policy. Repeating broad LMR relief or the quiet-only count experiment would duplicate prior negative work.

## Reproduction

Run python -B recheck.py here to rederive all eight result files from raw traces in a temporary directory and compare them exactly. It needs Python and NumPy. Verified locally. The manifest excludes engines, caches and console output. Each raw/NNN.npz holds main-loop rows and probe matrices. Columns follow prepare.py and probe.txt. Matched raw JSON uses fork.txt and matched/analyze.py. Cost records include the six scans per position, timing and counts. The three freeze files pin input and instrumentation hashes.

For a new collection use fresh directories with the same relative layout. Source the two published experiment directories beside this one with their archived cases, phase records and pin files at engines/pin as hashed by build.json. If pin files are absent, use the original verified Net 4 package and check hashes first. The copied base.py contains legacy runner helpers. Only import its utilities. From this directory run python -B prepare.py, then record the seven input hashes named in freeze.json and run python -B audit.py, python -B verify.py, python -B analyze.py, python -B followup.py and python -B overlap.py. In matched and then matched/cost run python -B setup.py, python -B audit.py and python -B analyze.py in each. Before each collection warm the compiled module once with python -B -c "from base import *; pin(0); start('audit')". The workers require Windows affinity and the stated environment. Outputs use exclusive creation. Recollection timings will vary.
