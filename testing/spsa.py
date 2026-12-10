#!/usr/bin/env python3
"""SPSA tuner (Fishtest style) for the Python/Numba Sage engine, driving fastchess.

Usage
  python3 testing/spsa.py run  --tag mytune [--config testing/spsa_params.json] [--workers 4]
                               [--games 20000] [--tc 5+0.05] [--pairs 2] [--engine-dir DIR] [--fresh]
  python3 testing/spsa.py stop --tag mytune     # graceful stop (finishes in-flight batches, saves)
  python3 testing/spsa.py show --tag mytune     # print current theta (JSON + SAGE_PARAMS string)
  Resume = just run again with the same --tag (state is read from results/spsa_<tag>.json; --fresh restarts).
  Ctrl-C / SIGTERM = graceful stop (second one kills engines immediately; the in-flight batches are lost,
  state on disk is always consistent).  Or `touch testing/results/spsa_<tag>.stop`.

How it works (Fishtest conventions)
  * N = total_games/2 "pair-iterations".  One batch (what a worker plays between two theta updates) is
    `pairs` game pairs = 2*pairs games, so it consumes `pairs` of the N pair-iterations.  k = number of
    pair-iterations already dispatched + 1 when a batch is dispatched.
  * per parameter i:  c_i = c_end * N^gamma ,  a_end = r_end * c_end^2 ,  a_i = a_end * (A+N)^alpha ,
    A = 0.1*N, alpha=0.602, gamma=0.101.     Schedules  c_k = c_i/k^gamma ,  a_k = a_i/(A+k)^alpha ,
    R_k = a_k / c_k^2   (so R_N = r_end).
  * batch: delta_i = +-1 (Bernoulli).  theta+ = clamp(theta + c_k*delta),  theta- = clamp(theta - c_k*delta).
    The two engines get SAGE_PARAMS with those values (ints rounded; floats to 4dp).  They play
    `pairs` game pairs (same book opening, colours swapped) -> from theta+'s point of view
    result = sum over pairs of (W - L)/2   (each pair is in [-1,1]; draws count 0).
  * update:  theta_i += R_k * c_k * result * delta_i      (clamped to [min,max]; theta is kept as float,
    only rounded when handed to an engine).   Fishtest does exactly this per game pair, we just batch.
  * Asynchronous: `workers` threads each play batches concurrently (one game at a time per worker, so
    workers == concurrent games); each uses the theta current at dispatch and applies its update on
    arrival, as Fishtest does.  Engine start-up (~7-10 s numba JIT) is paid once per engine per batch,
    which is why batches are >1 pair.
  * fastchess has no per-engine environment, so engines are launched as
    `cmd=/usr/bin/env args="SAGE_PARAMS=A=1,B=2 .../sage_py.sh <engine_dir>"` (no wrapper files needed).
Outputs (testing/results/): spsa_<tag>.json (state, rewritten after every update by default),
  spsa_<tag>.csv (one row per batch: theta after update + result), spsa_<tag>.log, spsa_<tag>_work/ (scratch).
"""
import argparse, ast, csv, json, math, os, random, re, signal, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
FASTCHESS = os.path.join(HERE, "fastchess")
WRAPPER = os.path.join(HERE, "sage_py.sh")
BOOK = os.path.join(HERE, "books", "UHO_Lichess_4852_v1.epd")
ALPHA, GAMMA = 0.602, 0.101
DEFAULT_CONFIG = os.path.join(HERE, "spsa_params.json")


def fmt(v, is_int):
    return str(int(round(v))) if is_int else f"{v:.4f}".rstrip("0").rstrip(".")


def sage_params_str(vals, ints):
    return ",".join(f"{k}={fmt(v, ints[k])}" for k, v in vals.items())


def engine_defaults(engine_dir):
    """Parse PARAMS defaults out of zsearch.py without importing it (numba import is slow)."""
    src = open(os.path.join(engine_dir, "zsearch.py")).read()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "PARAMS" for t in node.targets):
            return {kw.arg: ast.literal_eval(kw.value) for kw in node.value.keywords}
    raise SystemExit("PARAMS not found in zsearch.py")


class Tuner:
    def __init__(self, a, cfg):
        self.a, self.cfg = a, cfg
        self.tag = a.tag
        self.engine_dir = os.path.abspath(a.engine_dir or cfg.get("engine_dir") or os.path.join(os.path.dirname(HERE), "sage_refined"))
        self.tc = a.tc or cfg.get("tc", "5+0.05")
        self.pairs = a.pairs or cfg.get("pairs_per_iter", 2)
        self.workers = a.workers or cfg.get("workers", 4)
        self.total_games = a.games or cfg.get("games", 20000)
        self.save_every = a.save_every or cfg.get("save_every", 1)
        self.N = max(1, self.total_games // 2)               # pair-iterations
        self.A = 0.1 * self.N
        defaults = engine_defaults(self.engine_dir)
        self.names = list(cfg["params"].keys())
        self.ints, self.pmin, self.pmax, self.c_i, self.a_i = {}, {}, {}, {}, {}
        self.start = {}
        for n in self.names:
            p = cfg["params"][n]
            if n not in defaults:
                raise SystemExit(f"unknown engine param {n}")
            self.ints[n] = isinstance(defaults[n], int)
            self.pmin[n], self.pmax[n] = p["min"], p["max"]
            self.start[n] = p.get("start", defaults[n])
            if self.start[n] != defaults[n]:
                print(f"note: {n} start {self.start[n]} != engine default {defaults[n]}")
            c_end, r_end = p["c_end"], p.get("r_end", 0.002)
            if self.ints[n] and c_end < 0.5:
                print(f"warning: integer param {n} has c_end={c_end} < 0.5, perturbations will mostly round away")
            self.c_i[n] = c_end * self.N ** GAMMA
            self.a_i[n] = r_end * c_end ** 2 * (self.A + self.N) ** ALPHA
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.kill = threading.Event()
        self.children = set()
        self.state_path = os.path.join(RES, f"spsa_{self.tag}.json")
        self.csv_path = os.path.join(RES, f"spsa_{self.tag}.csv")
        self.log_path = os.path.join(RES, f"spsa_{self.tag}.log")
        self.stop_path = os.path.join(RES, f"spsa_{self.tag}.stop")
        self.work = os.path.join(RES, f"spsa_{self.tag}_work")
        os.makedirs(self.work, exist_ok=True)
        self.load_state()

    # ---- state ---------------------------------------------------------------------------
    def load_state(self):
        if os.path.exists(self.state_path) and not self.a.fresh:
            s = json.load(open(self.state_path))
            if sorted(s["theta"]) != sorted(self.names):
                raise SystemExit("param set in state differs from config; use --fresh or another --tag")
            self.theta = {n: float(s["theta"][n]) for n in self.names}
            self.pairs_dispatched = self.pairs_done = s["pairs_done"]
            self.iters, self.W, self.D, self.L = s["iterations"], s["W"], s["D"], s["L"]
            self.bad, self.elapsed0 = s.get("bad", 0), s.get("elapsed_s", 0.0)
            self.log(f"resumed {self.tag}: {self.iters} iterations, {self.pairs_done*2} games")
        else:
            for f in (self.csv_path, self.log_path, self.stop_path):
                if os.path.exists(f): os.remove(f)
            self.theta = dict(self.start)
            self.pairs_dispatched = self.pairs_done = 0
            self.iters = self.W = self.D = self.L = self.bad = 0
            self.elapsed0 = 0.0
        self.t0 = time.time()
        for f in (self.stop_path,):
            if os.path.exists(f): os.remove(f)

    def save_state(self):
        s = dict(tag=self.tag, tc=self.tc, engine_dir=self.engine_dir, pairs_per_iter=self.pairs,
                 total_games=self.total_games, pairs_done=self.pairs_done, iterations=self.iters,
                 games=self.pairs_done * 2, W=self.W, D=self.D, L=self.L, bad=self.bad,
                 elapsed_s=self.elapsed0 + time.time() - self.t0,
                 theta={n: round(self.theta[n], 5) for n in self.names},
                 engine_values={n: (int(round(self.theta[n])) if self.ints[n] else round(self.theta[n], 4)) for n in self.names},
                 sage_params=sage_params_str(self.theta, self.ints),
                 config=self.cfg, updated=time.strftime("%Y-%m-%d %H:%M:%S"))
        tmp = self.state_path + ".tmp"
        json.dump(s, open(tmp, "w"), indent=1)
        os.replace(tmp, self.state_path)

    def log(self, msg):
        line = time.strftime("%H:%M:%S ") + msg
        print(line, flush=True)
        with open(self.log_path, "a") as f: f.write(line + "\n")

    # ---- SPSA ------------------------------------------------------------------------------
    def clamp(self, n, v):
        return min(max(v, self.pmin[n]), self.pmax[n])

    def schedule(self, k):
        ck = {n: self.c_i[n] / k ** GAMMA for n in self.names}
        Rk = {n: (self.a_i[n] / (self.A + k) ** ALPHA) / ck[n] ** 2 for n in self.names}
        return ck, Rk

    # ---- games -----------------------------------------------------------------------------
    def play(self, wid, it, plus, minus):
        d = os.path.join(self.work, f"w{wid}"); os.makedirs(d, exist_ok=True)
        pgn, out = os.path.join(d, "g.pgn"), os.path.join(d, "fc.log")
        for f in (pgn,):
            if os.path.exists(f): os.remove(f)

        def eng(name, vals):
            sp = sage_params_str(vals, self.ints)
            return ["-engine", f"name={name}", "cmd=/usr/bin/env", f"args=SAGE_PARAMS={sp} {WRAPPER} {self.engine_dir}", "proto=uci"]
        cmd = [FASTCHESS, *eng("P", plus), *eng("M", minus), "-each", f"tc={self.tc}",
               "-rounds", str(self.pairs), "-games", "2", "-repeat", "-concurrency", "1",
               "-openings", f"file={BOOK}", "format=epd", "order=random", "-srand", str(random.randrange(1 << 30)),
               "-pgnout", f"file={pgn}", "-maxmoves", "200",
               "-draw", "movenumber=40", "movecount=8", "score=10", "-resign", "movecount=5", "score=800",
               "-recover", "-autosaveinterval", "0", "-ratinginterval", "0", "-startup-ms", "120000"]
        with open(out, "w") as lf:
            p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, start_new_session=True)
            with self.lock: self.children.add(p)
            while p.poll() is None:
                if self.kill.is_set(): self.killp(p); break
                time.sleep(0.5)
            with self.lock: self.children.discard(p)
        w = dl = l = 0; term = []
        if os.path.exists(pgn):
            for blk in re.split(r"\n\n(?=\[Event)", open(pgn, errors="replace").read()):
                wh, r = re.search(r'\[White "(.*?)"\]', blk), re.search(r'\[Result "(.*?)"\]', blk)
                if not (wh and r): continue
                res = r.group(1)
                t = re.search(r'\[Termination "(.*?)"\]', blk); t = t.group(1) if t else ""
                if res in ("1-0", "0-1"):
                    if (res == "1-0") == (wh.group(1) == "P"): w += 1
                    else: l += 1
                elif res == "1/2-1/2": dl += 1
                else: continue
                if re.search(r"illegal|disconnect|stall|forfeit|crash|time|abandon|unterminated", t, re.I) and not re.search(r"adjudication", t, re.I):
                    term.append(t)
        n = w + dl + l
        if n != 2 * self.pairs or term:
            keep = os.path.join(d, f"bad_{it}.pgn")
            if os.path.exists(pgn): os.replace(pgn, keep)
            tail = open(out, errors="replace").read()[-600:].replace("\n", " | ")
            self.log(f"it{it} w{wid}: games={n}/{2*self.pairs} abnormal={term} pgn={keep} fc_tail={tail if n != 2*self.pairs else ''}")
        return w, dl, l, term

    def killp(self, p):
        try: os.killpg(p.pid, signal.SIGKILL)
        except Exception: pass

    # ---- worker loop -----------------------------------------------------------------------
    def worker(self, wid):
        fails = 0
        while not self.stop.is_set():
            if os.path.exists(self.stop_path): self.stop.set(); self.log("stop file seen"); break
            with self.lock:
                if self.pairs_dispatched >= self.N: break
                k = self.pairs_dispatched + 1
                self.pairs_dispatched += self.pairs
                th = dict(self.theta)
            ck, Rk = self.schedule(k)
            delta = {n: random.choice((-1, 1)) for n in self.names}
            plus = {n: self.clamp(n, th[n] + ck[n] * delta[n]) for n in self.names}
            minus = {n: self.clamp(n, th[n] - ck[n] * delta[n]) for n in self.names}
            t1 = time.time()
            w, d, l, term = self.play(wid, self.iters + 1, plus, minus)
            if self.kill.is_set(): return
            if w + d + l == 0:
                fails += 1
                with self.lock: self.pairs_dispatched -= self.pairs
                self.log(f"w{wid}: batch produced no games (fail {fails})")
                if fails >= 5: self.log(f"w{wid}: giving up after 5 consecutive failures"); self.stop.set()
                time.sleep(5); continue
            fails = 0
            ngames = w + d + l
            pairs_played = max(1, ngames // 2)
            result = (w - l) / 2.0                      # sum over pairs of (W-L)/2 (partial batch -> scaled below)
            result *= (2 * self.pairs) / ngames if ngames != 2 * self.pairs else 1.0
            with self.lock:
                for n in self.names:
                    self.theta[n] = self.clamp(n, self.theta[n] + Rk[n] * ck[n] * result * delta[n])
                self.iters += 1; self.pairs_done += pairs_played
                self.W += w; self.D += d; self.L += l; self.bad += len(term)
                row = [self.iters, k, wid, round(time.time() - t1, 1), w, d, l, len(term), result] + \
                      [round(self.theta[n], 4) for n in self.names]
                new = not os.path.exists(self.csv_path)
                with open(self.csv_path, "a", newline="") as f:
                    cw = csv.writer(f)
                    if new: cw.writerow(["iter", "k", "worker", "sec", "W", "D", "L", "abnormal", "result"] + self.names)
                    cw.writerow(row)
                if self.iters % self.save_every == 0: self.save_state()
                g = self.pairs_done * 2
                self.log(f"it{self.iters} k={k} w{wid} +{w} ={d} -{l} (res {result:+.1f}) {time.time()-t1:.0f}s | "
                         f"total {g}/{self.total_games} games, W/D/L {self.W}/{self.D}/{self.L}, abnormal {self.bad}")

    def run(self):
        def handler(sig, frm):
            if self.stop.is_set():
                self.log("second signal: killing engines"); self.kill.set()
                with self.lock:
                    for p in list(self.children): self.killp(p)
            else:
                self.log("stop requested: finishing in-flight batches (signal again to kill)"); self.stop.set()
        signal.signal(signal.SIGINT, handler); signal.signal(signal.SIGTERM, handler)
        open(os.path.join(RES, f"spsa_{self.tag}.pid"), "w").write(str(os.getpid()))
        self.log(f"SPSA {self.tag}: {len(self.names)} params, tc={self.tc}, {self.workers} workers, {self.pairs} pairs/iter, "
                 f"N={self.N} pair-iters ({self.total_games} games), engine={self.engine_dir}")
        ths = [threading.Thread(target=self.worker, args=(i,), daemon=True) for i in range(self.workers)]
        for i, t in enumerate(ths): t.start(); time.sleep(1.0)       # stagger JIT start-ups
        while any(t.is_alive() for t in ths): time.sleep(0.5)
        with self.lock: self.save_state()
        self.log(f"finished/stopped at {self.pairs_done*2} games. SAGE_PARAMS=\"{sage_params_str(self.theta, self.ints)}\"")
        try: os.remove(os.path.join(RES, f"spsa_{self.tag}.pid"))
        except OSError: pass


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["run", "stop", "show"])
    ap.add_argument("--tag", required=True)
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    ap.add_argument("--workers", type=int); ap.add_argument("--games", type=int, help="total games budget (defines the schedule)")
    ap.add_argument("--tc"); ap.add_argument("--pairs", type=int, help="game pairs per iteration (batch)")
    ap.add_argument("--engine-dir"); ap.add_argument("--save-every", type=int)
    ap.add_argument("--fresh", action="store_true", help="ignore/overwrite existing state for this tag")
    a = ap.parse_args()
    os.makedirs(RES, exist_ok=True)
    sp = os.path.join(RES, f"spsa_{a.tag}.json")
    if a.cmd == "stop":
        open(os.path.join(RES, f"spsa_{a.tag}.stop"), "w").close()
        print("stop file written; the tuner exits after in-flight batches finish"); return
    if a.cmd == "show":
        s = json.load(open(sp))
        print(json.dumps(s["engine_values"], indent=1)); print(f'SAGE_PARAMS="{s["sage_params"]}"')
        print(f'games={s["games"]} W/D/L={s["W"]}/{s["D"]}/{s["L"]} elapsed={s["elapsed_s"]/3600:.2f}h'); return
    cfg = json.load(open(a.config))
    if os.path.exists(sp) and not a.fresh:      # resume keeps the config it started with
        cfg = json.load(open(sp)).get("config", cfg)
    if os.path.exists(sp) and not a.fresh and not a.games:   # keep the schedule the run started with
        a.games = json.load(open(sp))["total_games"]
    Tuner(a, cfg).run()


if __name__ == "__main__":
    main()
