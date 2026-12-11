#!/bin/bash
# usage: prof.sh engdir ms
cd ~/sage/epyc
rm -f prof.out
HOLD=60 ~/venv/bin/python prof.py $1 $2 > prof.out 2>/dev/null &
until grep -q START prof.out; do sleep 0.5; done
PID=$(awk '/START/{print $2}' prof.out)
perf record -F 4000 -p $PID -o perf2.data -- sleep $(python3 -c "print(4*$2/1000+0.5)") 2>/dev/null >/dev/null
perf report -i perf2.data --no-children --sort symbol 2>/dev/null | grep -v "^#" | grep -v "^$" | head -${3:-30} | cut -c1-100
echo $PID > prof.pid
