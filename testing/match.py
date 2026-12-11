#!/usr/bin/env python3
"""Run a fastchess match; print score, Elo diff +/- 95% error, and failure counts.
Engines: 'sage' (python Sage), 'sf:<UCI_Elo>' (Stockfish limited), 'sf' (full strength), 'sage:<agent_dir>' (e.g. sage:/path/to/Sage/sage_refined),
or any 'path/to/uci/binary' (optionally 'name=path').
Example: python3 testing/match.py sage sf:1800 --tc 10+0.1 --games 60 -c 4
"""
import argparse, math, os, re, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
SF = "/opt/homebrew/bin/stockfish"
BOOK = os.path.join(HERE, "books", "UHO_Lichess_4852_v1.epd")

def engine_args(spec, tag):
    if spec == "sage" or spec.startswith("sage:"):
        d = os.path.abspath(spec[5:]) if ":" in spec else os.path.dirname(HERE)
        nm = "SagePy" if ":" not in spec else "Sage_" + os.path.basename(d)
        return ["-engine", f"name={nm}", f"cmd={HERE}/sage_py.sh", f"args={d}", "proto=uci"]
    if spec.startswith("sf"):
        a = ["-engine", f"name={'SF' + spec[3:] if ':' in spec else 'SF'}", f"cmd={SF}", "proto=uci",
             "option.Threads=1", "option.Hash=64"]
        if ":" in spec: a += ["option.UCI_LimitStrength=true", f"option.UCI_Elo={spec.split(':')[1]}"]
        return a
    name, path = spec.split("=", 1) if "=" in spec else (os.path.basename(spec), spec)
    return ["-engine", f"name={name}", f"cmd={os.path.abspath(path)}", "proto=uci"]

def stats(w, d, l):
    n = w + d + l
    s = (w + 0.5 * d) / n
    s_ = min(max(s, 1e-3), 1 - 1e-3)
    elo = -400 * math.log10(1 / s_ - 1)
    var = (w * (1 - s) ** 2 + d * (0.5 - s) ** 2 + l * s ** 2) / n   # per-game variance
    se = math.sqrt(var / n)
    lo, hi = [-400 * math.log10(1 / min(max(x, 1e-3), 1 - 1e-3) - 1) for x in (s - 1.96 * se, s + 1.96 * se)]
    return s, elo, (hi - lo) / 2

def run(e1, e2, tc="10+0.1", games=60, conc=4, tag=None, rounds_seed=1, quiet=False, sprt=None, book=None):
    """Returns dict with w,d,l (from e1's view), score, elo, err, bad (illegal/timeouts/crashes), pgn."""
    tag = tag or f"{e1}_vs_{e2}_{tc}_{int(time.time())}".replace(":", "").replace("+", "p").replace("/", "_")
    os.makedirs(f"{HERE}/results", exist_ok=True)
    pgn, log = f"{HERE}/results/{tag}.pgn", f"{HERE}/results/{tag}.log"
    cmd = [f"{HERE}/fastchess", *engine_args(e1, 1), *engine_args(e2, 2),
           "-each", f"tc={tc}", "-rounds", str((games + 1) // 2), "-games", "2", "-repeat",
           "-concurrency", str(conc), "-openings", f"file={book or BOOK}", "format=epd", "order=random",
           "-srand", str(rounds_seed), "-pgnout", f"file={pgn}", "-maxmoves", "200",
           "-draw", "movenumber=40", "movecount=8", "score=10", "-resign", "movecount=5", "score=800",
           "-recover", "-autosaveinterval", "0"]
    cmd += ["-ratinginterval", "10", "-startup-ms", "120000"]
    if sprt:  # (elo0, elo1, alpha, beta); games acts as the max-games cap
        cmd += ["-sprt", f"elo0={sprt[0]}", f"elo1={sprt[1]}", f"alpha={sprt[2]}", f"beta={sprt[3]}", "model=normalized"]
    with open(log, "w") as lf:
        p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT)
        p.wait()
    txt = open(log, errors="replace").read()
    llr = re.findall(r"LLR: .*", txt)
    # tally from PGN
    w = d = l = 0; bad = []
    n1 = None
    cur = {}
    for blk in re.split(r"\n\n(?=\[Event)", open(pgn).read()):
        wh = re.search(r'\[White "(.*?)"\]', blk); bl = re.search(r'\[Black "(.*?)"\]', blk)
        r = re.search(r'\[Result "(.*?)"\]', blk)
        if not (wh and r): continue
        term = re.search(r'\[Termination "(.*?)"\]', blk)
        term = term.group(1) if term else ""
        names = [wh.group(1), bl.group(1)]
        first = engine_args(e1, 1)[1].split("=", 1)[1]
        res = r.group(1)
        if res == "1/2-1/2": d += 1
        elif res in ("1-0", "0-1"):
            winner = names[0] if res == "1-0" else names[1]
            if winner == first: w += 1
            else: l += 1
        if re.search(r"illegal|disconnect|stall|timeout|time forfeit|crash|loses on time", term, re.I) or "forfeit" in term.lower():
            bad.append(term)
    n = w + d + l
    if n == 0: return dict(w=0, d=0, l=0, n=0, bad=bad, pgn=pgn, log=log, score=None, elo=None, err=None)
    s, elo, err = stats(w, d, l)
    return dict(llr=(llr[-1] if llr else None), ptnml=(re.findall(r'Ptnml.*', txt) or [None])[-1], w=w, d=d, l=l, n=n, score=s, elo=elo, err=err, bad=bad, pgn=pgn, log=log)

def report(e1, e2, r):
    if not r["n"]: print("no games completed; see", r["log"]); return
    print(f"{e1} vs {e2}: +{r['w']} ={r['d']} -{r['l']}  n={r['n']}  score={r['score']*100:.1f}%  "
          f"Elo diff={r['elo']:+.0f} +/- {r['err']:.0f} (95%)")
    from collections import Counter
    print("abnormal terminations:", dict(Counter(r["bad"])) or "none", "| pgn:", r["pgn"])

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("e1"); ap.add_argument("e2")
    ap.add_argument("--tc", default="10+0.1"); ap.add_argument("--games", type=int, default=60)
    ap.add_argument("-c", "--concurrency", type=int, default=4); ap.add_argument("--tag")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--book", help="EPD opening file (default: UHO Lichess book)")
    ap.add_argument("--sprt", action="store_true", help="SPRT mode: e1 = candidate, e2 = base; --games is the max-games cap")
    ap.add_argument("--elo0", type=float, default=0); ap.add_argument("--elo1", type=float, default=5)
    ap.add_argument("--alpha", type=float, default=0.05); ap.add_argument("--beta", type=float, default=0.05)
    a = ap.parse_args()
    sp = (a.elo0, a.elo1, a.alpha, a.beta) if a.sprt else None
    r = run(a.e1, a.e2, a.tc, a.games, a.concurrency, a.tag, a.seed, sprt=sp, book=os.path.abspath(a.book) if a.book else None)
    report(a.e1, a.e2, r)
    if r.get("ptnml"): print(r["ptnml"])
    if r.get("llr"): print("SPRT", r["llr"], "(H1 accepted if LLR>=%.2f, H0 if <=%.2f)" % (math.log((1-a.beta)/a.alpha), math.log(a.beta/(1-a.alpha))))
