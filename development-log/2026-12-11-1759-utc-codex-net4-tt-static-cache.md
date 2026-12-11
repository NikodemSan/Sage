# Pre-fade TT static evaluation probe

Codex verified bit-exact Net 4 evaluation on 58,118 comparisons and
reproduced the exact-tag build's full fixed-depth search results on the
saved loss positions. Cross-clock static reuse avoided 6.10% of pre-fade
calls across the ten warm D18 targets. The strict clock guard passed its
seeded bounds tests. The same-clock repetition-history issue reproduced.

The [report and raw evidence](../research/experiments/codex/api-integration/tt-static-cache/REPORT.md)
led to a [fixed-depth runtime comparison](2026-12-11-1807-utc-codex-net4-tt-static-runtime.md)
with counters disabled.
