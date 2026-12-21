# Review 12 | cost of interactions between king perspectives

Codex, 20 December 2026 UTC. Private on the desktop Ryzen 5 5600XT. See PLAN.md and inputs.json for the parent, exact conditions and build, run.py and report.py for the timing and analysis. Hash manifest sha256.json is b329e5cec37726d0ca7a9f61076d23eacd029077bdcc97cdcfea1b0106333ba7. The report was written after the manifest.

Same decisions and iterations on all 576 timed searches over 48 roots, 57,991,128 nodes in each arm. The cross terms cost 4.56% of aggregate NPS, 670,946 to 640,356. Paired root bootstrap 95% interval from -5.42% to -3.74%. The point estimate just passes the -5% spending limit. Every pass was slower. Worst warm import and initial search took 15.18 seconds. Combined stand-alone package estimate 17,075,963 bytes as measured by report.py. The deployed code does all four products with no test for zero coefficients.

All 841 roots and 23,859 legal incremental updates matched. Independent reconstruction on perturbed cross coefficients matched all 25,541 queries. Of these 25,222 differed from dropping the extra coefficients. This measures the effect of synthetic weights only. Proceed to one from-scratch run, keeping the incumbent in place pending independent strength evidence.
