"""Drive testing/sage_py_uci.py main() in-process with a scripted UCI stream and inspect
agent.ENGINE.game_hashes to check that game history survives across `go` calls."""
import io, sys, importlib.util
wrap, root = sys.argv[1], sys.argv[2]
sys.argv = [wrap, root]
spec = importlib.util.spec_from_file_location("w", wrap); w = importlib.util.module_from_spec(spec); spec.loader.exec_module(w)
import agent
E = agent.ENGINE
moves = []
def go(extra):
    sys.stdin = io.StringIO(f"position startpos moves {' '.join(moves)}\ngo wtime 3000 btime 3000 winc 0 binc 0\n")
    out = io.StringIO(); so = sys.stdout; sys.stdout = out; w.main(); sys.stdout = so
    bm = out.getvalue().split()[-1]
    return bm
sys.stdin = io.StringIO("ucinewgame\n"); w.main()
# white = Sage; black shuffles Nf6/Ng8; we force-replace Sage's reply with a shuffle Nf3/Ng1 in the
# "moves" list to simulate a GUI game where the engine's move IS played (we play engine's own move).
seq = []
for ply in range(6):
    bm = go("")
    moves.append(bm); moves.append(["g8f6", "f6g8"][ply % 2] if bm else "")
    seq.append(bm)
    print("go#", ply, "engine played", bm, "len(game_hashes)=", len(E.game_hashes))
print("ply count in moves list:", len(moves))
sys.stdin = io.StringIO("ucinewgame\n"); w.main(); print("after ucinewgame len(game_hashes)=", len(E.game_hashes))
