"""Post-screen sensitivity only. The frozen selection includes all games."""
import gzip
import json
from statistics import mean
import chess

from changes import NAMES
from report import elo
from run import OUT


def main():
    dropped = []
    signed = {k:[] for k in NAMES}
    for file in sorted(OUT.glob('b*.json.gz')):
        for r in json.loads(gzip.decompress(file.read_bytes())):
            flags = []
            for g in r['games']:
                if g['reason'] != 'time':
                    continue
                b = chess.Board(r['fen'])
                for move,*_ in g['log'][:-1]:
                    b.push_uci(move)
                loser = g['white'] ^ int(b.turn == chess.BLACK)
                assert g['clock'][loser] < 0
                flags.append(dict(index=r['i'],fen=b.fen(),ply=len(g['log']),
                                  mask=r['masks'][loser],call=g['log'][-1],
                                  remaining_ms=g['clock'][loser]))
            if flags:
                dropped.extend(flags)
                continue
            for i, name in enumerate(NAMES):
                signed[name].append(r["score"] * (1 if r["masks"][0] & (2 << i) else -1))
    changes = {k:round(elo((1+mean(seq))/2),2) for k,seq in signed.items()}
    result = dict(flags=dropped, pairs=len(signed[NAMES[0]]), descriptive_elo=changes)
    print(result)
    (OUT/'sensitivity.json').write_text(json.dumps(result,indent=2)+'\n',newline='\n')

if __name__ == '__main__':
    main()
