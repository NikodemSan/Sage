#!/bin/bash
# Net 5 training driver (branch claude-net5). Plan and rationale: NET5_HANDOFF.md, NET5_RESULTS.md.
#
# train.py holds its whole training set in memory (~105M positions max on a 36 GB Mac), so the
# ~189M Lichess train positions are split into two halves ("segments"). Each segment is one epoch
# over half the Lichess shards + all own self-play (oversampled x SF_REPEAT); segments are chained
# (each starts from the previous checkpoint). One "pass" = 2 segments = every training position once.
# The learning rate follows ONE cosine from LR to LR_END across all segments; QAT only in the last.
# Held-out (validation) shards are train.py's fixed hash split, identical to Nets 2-4.
#
# Usage (from anywhere):
#   bash training/run_net5.sh                      start detached: log training/train_v5.log, pid training/train_v5.pid
#   STAGES=pilot bash training/run_net5.sh         ~5 min smoke test (512/16, 1,500 steps)
#   STAGES="h512 h1024" PASSES=4 bash training/run_net5.sh
#   STAGES=h512c PASSES=2 LR=6e-5 LR_END=1e-5 ...   continue a finished h512 run (CONT_FROM=ckpt, default its last segment) at low lr
#   STAGES=h512egc PASSES=2 LR=6e-5 LR_END=1e-5 ...   continuation with endgame oversampling
#   STAGES=h512eg ...   same recipe + endgame/opposite-bishop positions oversampled x EG_REPEAT (train.py --eg_repeat)
#   DRY_RUN=1 STAGES="pilot h512 h1024" bash training/run_net5.sh   print the commands only
# Resumable: a segment whose checkpoint and export both exist is skipped.
# The Mac is kept awake with caffeinate (-i idle, -s system sleep on AC power) while it runs.
set -euo pipefail
SELF="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"
cd "${NET5_DIR:-$(dirname "$SELF")}"

STAGES=${STAGES:-"pilot h512 h1024"}
PASSES=${PASSES:-4}
LR=${LR:-3e-4}
LR_END=${LR_END:-2e-5}
QAT_FRAC=${QAT_FRAC:-0.6}
SF_REPEAT=${SF_REPEAT:-3}
PILOT_STEPS=${PILOT_STEPS:-1500}
EG_REPEAT=${EG_REPEAT:-2}
PY=${PY:-python3}
LOG=train_v5.log

if [[ -z "${NET5_CHILD:-}" && -z "${DRY_RUN:-}" ]]; then
    "$PY" - "$SELF" "$LOG" <<'PY'
import os, subprocess, sys
script, log = sys.argv[1], sys.argv[2]
import shutil, time
os.makedirs('ckpt', exist_ok=True)
snap = os.path.abspath('ckpt/run_net5.%d.sh' % time.time())   # run a frozen copy: editing this file mid-run is then safe
shutil.copy(script, snap)
env = dict(os.environ, NET5_CHILD='1', NET5_DIR=os.getcwd())
p = subprocess.Popen(['caffeinate', '-is', 'bash', snap], stdout=open(log, 'a'), stderr=subprocess.STDOUT,
                     stdin=subprocess.DEVNULL, start_new_session=True, env=env)
open('train_v5.pid', 'w').write(str(p.pid))
print('started pid', p.pid, '- log:', os.path.abspath(log))
PY
    exit 0
fi

run() {
    echo "+ $*"
    [[ -n "${DRY_RUN:-}" ]] || "$@"
}

NLI=$("$PY" -c "from nnue_common import list_shards, split_files; t,_,_=split_files(list_shards()); print(sum('lichess' in f for f in t))")
HALF=$(( (NLI + 1) / 2 ))
S=$(( 2 * PASSES ))
mkdir -p nets/net5_work ckpt
echo "=== $(date -u +%FT%TZ) Net 5 driver: stages [$STAGES], $NLI lichess train shards, half=$HALF, passes=$PASSES ($S segments), lr $LR->$LR_END, qat $QAT_FRAC, sf_repeat $SF_REPEAT"

lr_at() { "$PY" -c "import math; i,S,a,b=$1,$2,$LR,$LR_END; print('%.3e' % (b + 0.5*(a-b)*(1+math.cos(math.pi*i/S))))"; }

init_net() {   # Net 4 widened to $1 hidden units / 16 king buckets, identical eval (embed_net.py)
    local f=nets/net5_work/init_h$1_k16.npz
    [[ -f $f ]] || run "$PY" embed_net.py nets/sf_v4_ft.npz "$f" --hidden "$1" --kb 16
    echo "$f"
}

for stage in $STAGES; do
    case $stage in
    pilot)
        init=$(init_net 512 | tail -1)
        echo "=== $(date -u +%FT%TZ) pilot: 512/16, $PILOT_STEPS steps on lichess half 0"
        run "$PY" -u train.py --kb 16 --hidden 512 --init_npz "$init" --epochs 1 --max_steps "$PILOT_STEPS" \
            --lr "$LR" --lr_end "$LR" --sf_repeat "$SF_REPEAT" --max_lichess_shards "$HALF" --lichess_offset 0 \
            --ckpt ckpt/net5_pilot.pt --out nets/net5_work/pilot_h512.npz
        ;;
    h512|h1024|h512eg|h1024eg|h512c|h512egc)
        H=${stage#h}; H=${H%c}; H=${H%eg}; tagname=$stage; extra=()
        [[ $stage == *eg* ]] && extra=(--eg_repeat "$EG_REPEAT")
        init=$(init_net "$H" | tail -1)
        for (( i = 0; i < S; i++ )); do
            ck=ckpt/net5_${tagname}_seg$i.pt
            if (( i == S - 1 )); then out=nets/sf_v5_${tagname}_ft.npz; qat=$QAT_FRAC; else out=nets/net5_work/${tagname}_seg$i.npz; qat=0; fi
            if [[ -f $ck && -f $out ]]; then echo "=== skip h$H segment $i (done)"; continue; fi
            if (( i == 0 )) && [[ $stage == *c ]]; then from=(--init "${CONT_FROM:-ckpt/net5_h${H}_seg7.pt}")   # continuation: start from the finished net
            elif (( i == 0 )); then from=(--init_npz "$init"); else from=(--init "ckpt/net5_${tagname}_seg$((i - 1)).pt"); fi
            off=$(( (i % 2) * HALF ))
            lr0=$(lr_at "$i" "$S"); lr1=$(lr_at $((i + 1)) "$S")
            echo "=== $(date -u +%FT%TZ) $tagname segment $((i + 1))/$S: lichess offset $off, lr $lr0->$lr1, qat $qat"
            run "$PY" -u train.py --kb 16 --hidden "$H" "${from[@]}" --epochs 1 --lr "$lr0" --lr_end "$lr1" \
                --qat_frac "$qat" --sf_repeat "$SF_REPEAT" --max_lichess_shards "$HALF" --lichess_offset "$off" \
                ${extra[@]+"${extra[@]}"} --ckpt "$ck" --out "$out"
        done
        ;;
    *) echo "unknown stage $stage"; exit 2 ;;
    esac
done
echo "=== $(date -u +%FT%TZ) Net 5 driver finished: [$STAGES]"
