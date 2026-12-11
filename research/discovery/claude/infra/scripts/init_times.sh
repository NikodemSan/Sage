#!/bin/bash
# usage: init_times.sh <python> <sage_root> <label>; prints wall + agent-reported init per mode, 3 reps
PY=$1; ROOT=$2; L=$3; export PYTHONDONTWRITEBYTECODE=1
run() { local s=$(date +%s.%N); local out; out=$(cd "$ROOT" && env "$@" "$PY" -c "import agent" 2>&1 | grep -o 'init=[0-9.]*s'); local e=$(date +%s.%N); printf "%s wall=%.2fs %s load=%s\n" "$L" "$(echo "$e-$s"|bc)" "$out" "$(cut -d' ' -f1 /proc/loadavg)"; }
for i in 1 2 3; do echo -n "nocache   "; run SAGE_NUMBA_CACHE=0; done
for i in 1 2 3; do d=$(mktemp -d); echo -n "emptycache"; run NUMBA_CACHE_DIR=$d; echo -n "warmcache "; run NUMBA_CACHE_DIR=$d; rm -rf $d; done
