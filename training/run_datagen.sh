#!/bin/bash
# Start (or resume: it always appends new shards) datagen detached. Log: training/datagen.log, pid: training/datagen.pid
cd "$(dirname "$0")"
python3 - <<'PY'
import subprocess, os
f = open('datagen.log', 'a')
p = subprocess.Popen(['python3', 'datagen.py', '--workers', os.environ.get('WORKERS','4'), '--nodes', '6000'], stdout=f, stderr=subprocess.STDOUT,
                     stdin=subprocess.DEVNULL, start_new_session=True)
open('datagen.pid', 'w').write(str(p.pid))
print('started pid', p.pid)
PY
