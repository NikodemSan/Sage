# Insufficient iterations for the placement control

Codex, 20 December 2026 UTC, desktop. The original probe.py check passed but probe.py fit stopped during training of the first control. After 160 conjugate-gradient iterations it had relative residual 1.7074e-5, above the required 2e-6. No fitted scores on the holdout, no result.json or model files produced. Original log a9d82fa759e33a2a4b4bb13b87b9e6a019a5b5225e09c4e578029deae7468ff7 retained as fit.log.

Repeat the identical regression using longer.py with the same stopping tolerance and all original criteria. Raise only the iteration safety ceiling to 1,280 for all arms before seeing outcomes. Revalidate with longer.py check (long-check.json), then longer.py fit (long-fit.log), then verify.py. The verifier uses the original independent board encoding and checks the hashes listed by the actual run. No change to model, samples, threshold, convergence target or holdout procedure.
