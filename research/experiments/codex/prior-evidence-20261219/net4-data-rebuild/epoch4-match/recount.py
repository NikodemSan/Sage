from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import subprocess

import chess.pgn
import numpy as np

base = Path(__file__).resolve().parent
desktop = base / 'desktop'
plan = json.loads((desktop / 'plan.json').read_bytes())
pin = plan['source']
git = ['git','-C','Sage']
for name, sha in plan['files']['pin'].items():
    raw = subprocess.check_output(git+['cat-file','blob',f'{pin}:sage_epyc/{name}'])
    assert hashlib.sha256(raw).hexdigest() == sha
    assert raw == (base/'engines/pin'/name).read_bytes()
    if name != 'weights.npz':
        assert raw == (base/'engines/candidate'/name).read_bytes()
assert (base/'engines/candidate/weights.npz').read_bytes() == (base.parent/'fast/run/epoch-4.npz').read_bytes()
pairs = defaultdict(list)
wdl = Counter()
white_black = defaultdict(Counter)
reasons = Counter()
seen = set()
for cpu in plan['lanes']:
    lane = desktop/f'cpu{cpu}'
    with (lane/'match.pgn').open(encoding='utf-8') as f:
        for spec in plan['schedule'][str(cpu)]:
            game = chess.pgn.read_game(f)
            assert game and not game.errors
            board = game.board()
            assert board.fen() == spec['fen']
            assert game.headers['White'] == spec['white'] and game.headers['Black'] == spec['black']
            assert (spec['fen'], spec['white']) not in seen
            seen.add((spec['fen'], spec['white']))
            for move in game.mainline_moves():
                assert move in board.legal_moves
                board.push(move)
            if board.is_checkmate():
                result = '0-1' if board.turn else '1-0'
                reason = 'checkmate'
            else:
                assert board.is_stalemate() or board.is_repetition(3) or board.is_fifty_moves()
                reason = 'stalemate' if board.is_stalemate() else 'threefold_repetition' if board.is_repetition(3) else 'fifty_moves'
                result = '1/2-1/2'
            assert game.headers['Termination'] == reason and game.headers['Result'] == result
            reasons[reason] += 1
            colour = 'white' if spec['white']=='candidate' else 'black'
            points = {'1-0':1., '0-1':0., '1/2-1/2':.5}[result]
            if colour == 'black':
                points = 1. - points
            pairs[spec['fen']].append(points)
            outcome = {1.:'win',.5:'draw',0.:'loss'}[points]
            wdl[outcome] += 1
            white_black[colour][outcome] += 1
        assert chess.pgn.read_game(f) is None
assert len(pairs)==24 and all(len(x)==2 for x in pairs.values())
summary=json.loads((desktop/'SUMMARY.json').read_bytes())
assert [wdl[k] for k in ('win','draw','loss')]==summary['wdl']
assert reasons == summary['terminations']
values = [sum(pair)/2 for pair in pairs.values()]
assert values == summary['pair_scores']
score = sum(values)/len(values)
assert score == summary['score']
elo = [400*math.log10(p/(1-p)) for p in (score,*summary['paired_95'])]
report = dict(files_checked=len(plan['files']['pin']),wdl=wdl,by_colour=white_black,terminations=reasons,
              score=score,head_to_head_elo=elo[0],transformed_interval=elo[1:])
print(json.dumps(report, indent=2))
(base/'independent.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
