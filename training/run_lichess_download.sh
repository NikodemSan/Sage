#!/bin/bash
# resumable download of the lichess eval db (22.5GB); loops until complete. Log: data/lichess_eval/download.log
cd "$(dirname "$0")/data/lichess_eval"
URL=https://database.lichess.org/lichess_db_eval.jsonl.zst
TOTAL=22553228074
while [ "$(stat -f %z lichess_db_eval.jsonl.zst 2>/dev/null || echo 0)" -lt $TOTAL ]; do
  curl -L -C - -sS --connect-timeout 30 -o lichess_db_eval.jsonl.zst $URL >> download.log 2>&1
  sleep 5
done
echo complete >> download.log
