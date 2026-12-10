#!/bin/bash
# Convert (more of) the downloaded lichess eval db into shards. Resumes from data/lichess_eval/progress.json. Log: lichess_convert.log
cd "$(dirname "$0")"
python3 - <<'PY'
import subprocess, os
f = open('lichess_convert.log', 'a')
p = subprocess.Popen(['nice', '-n', '19', 'python3', 'lichess_convert.py', '--keep', os.environ.get('KEEP', '0.25'), '--procs', '2'], stdout=f, stderr=subprocess.STDOUT,
                     stdin=subprocess.DEVNULL, start_new_session=True)
open('lichess_convert.pid', 'w').write(str(p.pid)); print('started', p.pid)
PY
