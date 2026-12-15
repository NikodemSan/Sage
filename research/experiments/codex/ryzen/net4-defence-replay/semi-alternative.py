from audit import ROOT, STOCKFISH, chess, configure, oracle_search, pin, position, read, sha, write
pin(4)
p=read(ROOT/'plan.json'); assert sha(STOCKFISH)==p['stockfish_sha256']
c=read(ROOT/'cases.json')['cases'][38]; assert (c['opening'],c['san'])==('semi-slav-meran','Bh4+')
b=position(c); m=chess.Move.from_uci('f3e4'); assert m in b.legal_moves
with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH),cwd=STOCKFISH.parent,timeout=120) as sf:
    configure(sf,p)
    grades={depth:oracle_search(sf,b,chess.engine.Limit(depth=depth),m) for depth in p['depths']}
assert all(g['depth']==depth and not g['bounded'] for depth,g in grades.items())
write(ROOT/'raw/semi-alternative.json',dict(id=38,move=m.uci(),cpu=4,depths=p['depths'],plan_sha256=sha(ROOT/'plan.json'),stockfish_sha256=sha(STOCKFISH),grades=grades))
print(b.san(m),[(d,g['cp']) for d,g in grades.items()])
