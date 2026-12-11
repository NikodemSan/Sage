#!/bin/bash
# usage: ab.sh <name> <base_dir_on_vm> [depth] -- sync sage_epyc to ~/sage/epyc/<name>; 3x concurrent fixed-depth A/B
N=$1; B=$2; D=${3:-16}
rsync -az --exclude __pycache__ --exclude syzygy -e "ssh -i $HOME/.ssh/<ssh-key>" <home>/Sage/sage_epyc/ <vm-user>@<vm-ip>:sage/epyc/$N/ || exit 1
ssh -i ~/.ssh/<ssh-key> <vm-user>@<vm-ip> "cd ~/sage/epyc; ln -sfn ~/sage/eng_sf_v4_ft/syzygy $N/syzygy; P=~/venv/bin/python;
for i in 1 2 3; do \$P npsbench.py sage $B 0 $D > ab_b_${N}_\$i.txt 2>/dev/null & \$P npsbench.py sage $N 0 $D > ab_n_${N}_\$i.txt 2>/dev/null & done; wait
python3 - <<PY
import json,glob
for k in ('b','n'):
    r=[json.loads(open(f).read().splitlines()[-1]) for f in sorted(glob.glob('ab_'+k+'_${N}_*.txt'))]
    print(k, r[0]['dir'], 'nodes', set(x['nodes'] for x in r), 'secs', [x['secs'] for x in r], 'mean', round(sum(x['secs'] for x in r)/len(r),3), 'init', [x['init_s'] for x in r])
PY"
