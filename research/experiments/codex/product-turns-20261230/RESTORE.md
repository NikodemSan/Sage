# Recount the locked selection

Run `python -B reproduce.py` here with Node available. This uses the original locked selector, unchanged inputs and a clean temporary sibling. It checks every value of both generated JSON files. Running `node select.mjs` directly with pre-existing output in this directory can fail its strict equality check because JSON stores negative zero as ordinary zero. This affects displayed medians of negated scores. The replay consumes the saved target schedule. Its hash and all decision limits stay unchanged.
