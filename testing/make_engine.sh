#!/bin/bash
# make_engine.sh NET.npz NAME : engine dir testing/opponents/NAME = sage_epyc + this net (eg scaling as in sage_epyc: off)
set -e; W=$(cd "$(dirname "$0")/.." && pwd); D=$W/testing/opponents/$2
rsync -a --delete --exclude __numba_cache__ --exclude __pycache__ "$W/sage_epyc/" "$D/"
cp "$1" "$D/weights.npz"; echo "engine $D <- $1 ($(shasum -a 256 "$1" | cut -c1-12))"
