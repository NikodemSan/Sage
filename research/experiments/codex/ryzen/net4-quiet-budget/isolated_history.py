from window import chess
WATCH=('KEY', 'MOVE', 'PROMOTE', 'MAIN', 'QS', 'TT', 'LIST', 'PICKED', 'SEARCHED', 'REDUCED', 'FULL', 'DEPTH', 'ALPHA', 'BETA', 'RESULT', 'SCORE_RANK', 'LEGAL_RANK', 'SCORE', 'HISTORY', 'SEE', 'REDUCTION', 'TRACE_DEPTH', 'PICK_DEPTH', 'FULL_DEPTH', 'HASH_MOVE', 'STAND', 'CUT', 'PV', 'POLICY_COUNT', 'ALT', 'TOTAL_LMP', 'DISPLACED', 'FIRST_QUIET', 'SURVIVE', 'FIRST_SURVIVE', 'ADMITTED', 'RAISED', 'CUTOFF', 'REPLY_LMP', 'REPLY_DISPLACED', 'REPLY_SURVIVE', 'REPLY_PRIOR_CAP', 'REPLY_FAILLOW', 'REPLY_MARGIN', 'ALT_DEPTH', 'ALT_RANK', 'ALT_RED', 'ALT_FULL', 'ALT_FAILLOW', 'ALT_MARGIN', 'ALT_PRIOR_CAP')
def run_case(index, case, game, plan):
    import agent
    import zboard as zb
    import zsearch as zs

    engine = agent.ENGINE
    engine.new_game()
    engine.sinfo[:] = 0
    board = chess.Board(game['fen'])

    def encode(pos, move):
        bd, st, buf = engine.bd.copy(), engine.st.copy(), engine.mvbuf[0].copy()
        zb.set_fen(bd, st, pos.fen())
        count = zb.gen_moves(bd, st, buf, False)
        encoded, = (int(m) for m in buf[:count] if zb.move_to_uci(m) == move)
        key = int(zb.compute_hash(bd, st))
        return (key if key < 2**63 else key - 2**64), encoded

    def search(pos, nodes, depth, forced='', watch=(0, 0, 0)):
        move, score, complete = engine.search(pos.fen(), 60000, 90000, max_depth=depth, allow_rescue=False,
                                              node_cap=nodes, forced=forced, watch=watch)
        info = engine.last_info
        assert info['stats']['nodes'] <= nodes
        return dict(move=move, score=score, depth=complete, info=info,
                    watch={k.lower(): int(engine.sinfo[getattr(zs,'SI_W_'+k)]) for k in WATCH[3:]},
                    pv=zs.find_pv(engine.bd,engine.st,engine.undo,engine.hs,engine.tt,max_len=14))

    def snapshot():
        return (list(engine.game_hashes), *(getattr(engine, k).copy() for k in plan['state']))

    def restore(state):
        hashes, *arrays = state
        engine.game_hashes = list(hashes)
        for key, array in zip(plan['state'], arrays, strict=True):
            getattr(engine, key)[:] = array

    def matched(pos, logged, watch=(0, 0, 0)):
        cap, depth = logged['nodes'], logged['depth']
        origin = snapshot()
        normal = search(pos, cap+1, depth, watch=watch)
        used_depth = depth
        exact = lambda r: (r['move'],r['score'],r['info']['stats']['nodes']) == (logged['move'],logged['score_cp'],cap)
        if not exact(normal) and normal['info']['stats']['nodes'] < cap:
            restored_normal = snapshot()
            restore(origin)
            deeper = search(pos, cap, depth+1, watch=watch)
            if exact(deeper):
                normal, used_depth = deeper, depth+1
            else:
                restore(restored_normal)
                engine.set_position(pos.fen())
        return normal, used_depth, exact(normal)

    prime = []
    for row, move in zip(game['moves'][:len(case['prefix'])], case['prefix'], strict=True):
        assert row['request']['fen'] == board.fen() and row['response']['move'] == move
        logged = row['response']
        if row['engine'] == case['arm'] and not logged['tablebase'] and row['request']['time_left_ms'] >= 100:
            if logged['depth'] and logged['nodes']:
                replay, _, exact = matched(board, logged)
                prime.append({'ply':row['ply'], 'exact':exact, 'logged':logged,
                              'replay':dict(move=replay['move'], score=replay['score'], depth=replay['depth'],
                                            nodes=replay['info']['stats']['nodes'])})
            else:
                engine.set_position(board.fen())
            engine.push_own_move(encode(board, move)[1])
        board.push_uci(move)
    assert board.fen() == case['fen']
    state = snapshot()
    logged = case['logged']['response']
    cap = logged['nodes']
    preferred = case['grades']['22']['best']['move']
    played = logged['move']
    child = board.copy()
    child.push_uci(played)
    replies = [case['grades'][str(d)]['played']['pv'][1:2] for d in (20,22)]
    reply = replies[0][0] if replies[0] and replies[0]==replies[1] else None
    watch = (*encode(child,reply),0) if reply else (0,0,0)
    alternate = encode(board,preferred)[1]
    watch = (*watch,alternate)
    baseline, depth, exact = matched(board, logged, watch)
    assert exact and all(m['exact'] for m in prime)
    variants={}
    d=logged['depth']
    for name,m in [('played',played),('alternative',preferred)]:
        restore(state)
        v=search(board,3*cap+1,d,forced=m,watch=watch)
        assert v['move']==m
        variants[name]=v
    arms=[]
    if baseline['watch']['reply_survive']>0:
        arms.append(('direct',6,cap+1))
    for name,policy in [('quiet_count',4),('alternate_full',5)]:
        if plan['targets'][str(index)][name]:
            arms.append((name,policy,3*cap+1))
    for name,policy,budget in arms:
        restore(state)
        variants[name]=search(board,budget,d,watch=(*watch[:2],policy,alternate))
    return dict(id=index,reply=reply,prime=prime,ordinary=baseline,archive_exact=exact,analyses=variants)
