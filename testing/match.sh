#!/bin/bash
# Thin wrapper: testing/match.sh <cand> <base> [--tc 10+0.1] [--games N] [-c 4] [--sprt --elo0 0 --elo1 5 --alpha .05 --beta .05]
# engine specs: sage | sage:<agent_dir> | sf:<UCI_Elo> | sf | path/to/uci_binary
exec /Library/Frameworks/Python.framework/Versions/3.12/bin/python3 "$(dirname "$0")/match.py" "$@"
