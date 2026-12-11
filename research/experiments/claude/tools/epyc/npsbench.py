"""NPS/depth at fixed wall time per position, single process, fresh numba cache.
usage: npsbench.py sage|taha <engine_dir> <ms_per_pos> [fixed_depth]
Prints per-position nodes/depth and totals. For sage with fixed_depth, also prints bench node count."""
import os, sys, time, tempfile, json
os.environ["NUMBA_CACHE_DIR"] = tempfile.mkdtemp(prefix="nb_")
kind, d, ms = sys.argv[1], os.path.abspath(sys.argv[2]), float(sys.argv[3])
fixed_depth = int(sys.argv[4]) if len(sys.argv) > 4 else 0
sys.path.insert(0, d); os.chdir(d)
FENS = [
    "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1",
    "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "r1bq1rk1/pp2bppp/2n1pn2/3p4/2PP4/2N1PN2/PP1B1PPP/R2QKB1R w KQ - 0 8",
    "r2q1rk1/1b1nbppp/p2ppn2/1p6/3NP3/1BN1BP2/PPPQ2PP/2KR3R w - - 0 11",
    "2rq1rk1/pp1bppbp/3p1np1/4n3/3NP3/1BN1BP2/PPPQ2PP/2KR3R w - - 5 12",
    "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
    "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1",
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "8/8/4k3/3p4/3P4/4K3/8/8 w - - 0 1",
    "r1b2rk1/2q1bppp/p2p1n2/np2p3/3PP3/5N1P/PPBN1PP1/R1BQR1K1 w - - 1 13",
    "3r2k1/pp3ppp/2n1b3/2p5/2P5/1P2BN2/P4PPP/3R2K1 w - - 0 22",
]
t0 = time.perf_counter()
_o = sys.stdout; sys.stdout = sys.stderr
import agent
sys.stdout = _o
init = time.perf_counter() - t0
rows = []
if kind == "sage":
    import zsearch as zs
    E = agent.ENGINE
    for f in FENS:
        E.new_game()
        if fixed_depth:
            t = time.perf_counter(); E.search(f, 1e12, 1e12, max_depth=fixed_depth); el = time.perf_counter() - t
        else:
            t = time.perf_counter(); E.search(f, 1e12, ms); el = time.perf_counter() - t
        rows.append((int(E.sinfo[zs.SI_NODES]), int(E.last_info.get("depth", 0)), el))
else:
    from engine import board as bo, search as se
    for f in FENS:
        agent.reset_game(500)
        bb, mb, ps, pk, ph, _, _ = agent._board_state
        bo.load_fen(f, bb, mb, ps, pk, ph)
        t = time.perf_counter()
        if fixed_depth:
            r = se.search(agent._search_context, max_depth=fixed_depth)
        else:
            r = se.search(agent._search_context, soft_ns=0, hard_ns=time.monotonic_ns() + int(ms * 1e6))
        el = time.perf_counter() - t
        rows.append((int(r.nodes), int(r.depth), el))
N = sum(r[0] for r in rows); T = sum(r[2] for r in rows)
for f, r in zip(FENS, rows):
    print(f"{r[0]:9d} d{r[1]:2d} {r[2]*1000:7.0f}ms {r[0]/r[2]/1000:6.0f}kn/s  {f[:40]}")
print(json.dumps(dict(kind=kind, dir=d, init_s=round(init, 2), nodes=N, secs=round(T, 3), knps=round(N / T / 1000, 1),
                      mean_depth=round(sum(r[1] for r in rows) / len(rows), 2))))
