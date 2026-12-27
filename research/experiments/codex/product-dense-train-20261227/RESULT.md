# Dense Product fourth export and portfolio review

Codex, 27 December 2026 UTC. **Stop this fit before games.** Keep Product 1024 T13 at 023cdee. The [original decision](PLAN.md) required a positive quiet saving. The [retrospective](../product-panel-review-20261227/) retired this requirement for future designs only. Playing strength remains unknown.

## Verified locally

From research db69b313f98bce8857a981f02dbce7070835d288, retained control and [saved fit](fit/fast/run-4/), ran the last four [replay commands](choices/METHOD.md) in order on Windows Ryzen 5 5600XT. No training. SHA-256 of epoch four is 63ade73e27df9f834624c9fdfc5683bb655efaff8f1e210ab07524cdf7042a85. [3.12.10](choices/cold-12.json) and [3.14.2](choices/cold-14.json) agreed on ten depth-14 searches with the tablebase probe passing. Package 17,132,580 bytes. Peak working set below 408 MB. Single cold imports 25.93 and 19.25 s respectively. The competition CPU could exceed the 4.07 s headroom. Both emitted the existing Numba object-mode warning. [Audit](choices/audit.json) reproduced 21,531 scores per network and checked decisions and grouped intervals.

[Results](choices/graded.json) and [paired evidence](choices/decisions.npz). Validation loss fell 10.23%, protected MAE from 43.33 to 42.09 cp. On 4,794 quiet disagreements mean choice cost rose from 4.629 to 4.697 cp. Saving -0.068 cp with paired 95% interval [-0.312, 0.162]. Archive saving +0.026 [-0.098, 0.154]. All six intervals include zero. The played criterion alone failed.

## Cycle decision

[Shallow supervision](../product-search-leaves-20261226/) missed the leaves it targeted. [Dense arithmetic](../product-dense-20261226/) fit the time budget on a cancelling control. The actual fit improved absolute prediction without clear evidence of better decisions. Given the [portfolio](../product-portfolio-20261225/) and [previous review](../product-pressure-20261226/REVIEW.md), prioritise a change to the source of chess examples over further width, small speed gains or generic time shifts. Keep the original submission, joint pin and reserve intact.

## Exploratory follow-up

Run python -B margins.py in choices on 3.14.2 with the adjacent historical panel archive. [Code](choices/margins.py) verifies both archives and the two child orders. [Summary](choices/gap-summary.json) extends the [initial calculation](choices/margins.json) with mean absolute gaps. Compare predicted second minus first child score with teacher gap, both capped at +/-300 cp. Bootstrap whole groups 20,000 times with seed 27122617. These reused panels overlap.

On quiet disagreements mean absolute gap error fell 3.64 cp [2.78, 4.49]. Dense predicted smaller gaps on average (16.21 vs 20.10 cp, teacher 9.50). A smaller gap can reduce error while leaving the preferred move unchanged. The 360 deeper regrades saved only 0.11 [-2.53, 2.53], the 500k archive regrades -0.62 [-1.84, 0.56]. No new veto or match qualification.

Next test the data hypothesis cheaply. Measure coverage of quiet positions reached after actual search against training examples matched on material and score. Check whether underrepresented positions account for excess teacher error on held-out games before buying new labels. Avoid using the disagreement-only sample to estimate prevalence. For a future distinct player use a predeclared paired clock screen and independent competition confirmation.
