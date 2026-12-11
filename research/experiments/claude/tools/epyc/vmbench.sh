#!/bin/bash
# usage: vmbench.sh <name> [fd_depth] [base_dir]  -- syncs sage_epyc to ~/sage/epyc/<name> and benchmarks vs base
N=$1; B=${3:-<vm-home>/sage/eng_sf_v3w_ft}
rsync -az --exclude __pycache__ --exclude syzygy -e "ssh -i $HOME/.ssh/<ssh-key>" <home>/Sage/sage_epyc/ <vm-user>@<vm-ip>:sage/epyc/$N/ || exit 1
ssh -i ~/.ssh/<ssh-key> <vm-user>@<vm-ip> "cd ~/sage/epyc; ln -sfn ~/sage/eng_sf_v3w_ft/syzygy $N/syzygy; P=~/venv/bin/python;
\$P npsbench.py sage $B 1000 > r_base_${N}1.txt 2>/dev/null & \$P npsbench.py sage $N 1000 > r_${N}_1.txt 2>/dev/null &
\$P npsbench.py sage $B 1000 > r_base_${N}2.txt 2>/dev/null & \$P npsbench.py sage $N 1000 > r_${N}_2.txt 2>/dev/null &
\$P npsbench.py sage $N 0 ${2:-16} > r_${N}_fd.txt 2>/dev/null & wait; tail -qn1 r_base_${N}?.txt r_${N}_?.txt r_${N}_fd.txt"
