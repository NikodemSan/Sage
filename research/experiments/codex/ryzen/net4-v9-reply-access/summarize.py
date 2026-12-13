"""Summarize archive fidelity and paired move quality from completed replays."""
from scout import ROOT, chess, read, sha, write


def compare(row, baseline, intervention, depths):
    moves = baseline['move'], intervention['move']
    if moves[0] == moves[1]:
        return {'delta_cp': [0] * len(depths), 'result': 'same move'}
    scores = [[row['grade'][str(d)][move] for move in moves] for d in depths]
    if any(g['bounded'] for pair in scores for g in pair):
        return {'delta_cp': None, 'result': 'bounded'}
    delta = [after['cp'] - before['cp'] for before, after in scores]
    if min(delta) >= 30:
        verdict = 'improved'
    elif max(delta) <= -30:
        verdict = 'regressed'
    else:
        verdict = 'changed, mixed or small'
    return {'delta_cp': delta, 'result': verdict}


def describe(row, depths):
    case = row['case']
    logged = case['logged']['response']
    board = chess.Board(case['fen'])
    played = board.san(chess.Move.from_uci(logged['move']))
    baseline = row['ordinary']
    result = {k: case[k] for k in ('archive', 'round', 'opening', 'arm', 'control', 'ply', 'turn', 'score')}
    result.update(id=row['id'], archive_exact=row['archive_exact'], reproduced=baseline['move']==logged['move'],
                  played=played, archived_nodes=logged['nodes'], archived_depth=logged['depth'],
                  oracle_played_cp=[case['grades'][str(d)]['played']['cp'] for d in depths],
                  oracle_preferred_cp=[case['grades'][str(d)]['best']['cp'] for d in depths])
    searches = {'baseline': baseline, **row['analyses']}
    for name, arm in searches.items():
        on_defence = name in ('defender', 'forced_defence')
        pos = board.copy(stack=False)
        if on_defence:
            pos.push_uci(logged['move'])
        item = dict(move=pos.san(chess.Move.from_uci(arm['move'])), score_cp=arm['score'],
                    depth=arm['depth'], nodes=arm['info']['stats']['nodes'],
                    pv=arm['pv'], partial=arm['info']['partial_iteration_used'], watch=arm['watch'])
        if name in ('priority', 'extra'):
            item.update(compare(row, baseline, arm, depths))
        result[name] = item
    if row['reply']:
        board.push_uci(logged['move'])
        reply = chess.Move.from_uci(row['reply'])
        result['reply'] = board.san(reply)
        result['quiet_reply'] = not (board.is_capture(reply) or board.gives_check(reply) or reply.promotion)
    return result


if __name__ == '__main__':
    plan = ROOT/'replay-plan.json'
    replay = read(ROOT/'replays.json')
    assert replay['plan'] == sha(plan)
    assert all(r['plan'] == replay['plan'] for r in replay['results'])
    rows=[describe(r['row'], read(plan)['depths']) for r in replay['results']]
    write(ROOT/'summary.json', dict(replays=sha(ROOT/'replays.json'), cases=rows))
    for row in rows:
        print(row['id'], row['opening'], row['control'], row['archive_exact'], row['reproduced'],
              row['played'], row.get('reply'), row['baseline']['move'],
              *((key,row[key]['move'],row[key]['depth'],row[key]['delta_cp']) for key in ('priority','extra') if key in row))
