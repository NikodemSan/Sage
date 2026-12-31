"""Engine driver: owns the arrays, runs iterative deepening under a time budget, keeps game history."""

import os
import threading
import time

import numpy as np

import netconfig
from netconfig import H, N, ROWS, CONTRACT
import zboard as zb
import zeval as ze
import zsearch as zs

HERE = os.path.dirname(os.path.abspath(__file__))

ANTI_REPEAT = os.environ.get("SAGE_STAGE3ER2_ANTI_REPEAT", "1") == "1"
ANTI_REPEAT_MIN_SCORE = 150
ANTI_REPEAT_RESCUE_FLOOR = 100
ANTI_REPEAT_MIN_DEPTH = 6
ANTI_REPEAT_MAX_DEPTH = 8
ANTI_REPEAT_MAX_MS = 80.0


def _board_field(name):
    # Replacing a board array must update the original storage seen by Numba.
    def get(engine):
        return engine._storage[name]

    def set_field(engine, value):
        engine._storage[name][:] = value

    return property(get, set_field)


def _aligned(shape, dtype, step=1 << 21):
    """Zeroed array that starts on a multiple of step bytes. numpy starts large arrays 16 bytes
    into a page, where every 64-byte load would touch two cache lines."""
    dtype = np.dtype(dtype)
    size = int(np.prod(shape)) * dtype.itemsize
    raw = np.zeros(size + step, dtype=np.uint8)
    skip = -raw.ctypes.data % step
    return raw[skip : skip + size].view(dtype).reshape(shape)


def _aligned_copy(a):
    out = _aligned(a.shape, a.dtype)
    out[...] = a
    return out


class Engine:
    bd = _board_field("bd")
    st = _board_field("st")
    undo = _board_field("undo")
    hs = _board_field("hs")

    def __init__(self, nnue_path: str | None = None, tt_bits: int = zs.TT_BITS) -> None:
        assert 1 << tt_bits == zs.TT_SIZE, "TT size is compiled into the search"
        # The hash table starts on a cache line, so that no slot is spread over two.
        kind = zs.WORK_DTYPE
        lead = -kind.fields["tt"][1] % 64
        self._work = _aligned((lead + kind.itemsize,), np.uint8)[lead:].view(kind)
        self._storage = self._work[0]
        self.bd, self.st, self.undo, self.hs = zb.new_state()
        self.contempt = 0
        self.sinfo = self._storage["sinfo"]
        self.tinfo = self._storage["tinfo"]
        self.ss = self._storage["ss"]
        self.mvbuf = self._storage["mvbuf"]
        self.scbuf = self._storage["scbuf"]
        self.killers = self._storage["killers"]
        self.history = self._storage["history"]
        self.counter = self._storage["counter"]
        self.caphist = self._storage["caphist"]
        self.cont = self._storage["cont"]
        self.corr = self._storage["corr"]
        self.tt = self._storage["tt"]
        self.tbl_mg = ze.TBL_MG.copy()
        self.tbl_eg = ze.TBL_EG.copy()
        self.mode = 0
        self.blend = 0
        self.w1, self.b1, self.w2, self.b2 = ze.dummy_nn()
        self.acc = _aligned((zb.MAX_PLY + 18, 2, self.w1.shape[1] + 32), np.int32)
        if nnue_path:
            self.load_nnue(nnue_path)
        self.game_hashes: list[int] = []
        self.last_fen = ""
        self.last_move = 0
        self.prev_move_score = None
        self._ponder: threading.Thread | None = None
        self.pondering = False
        self.abort = False
        self.last_info = {}

    def load_nnue(self, path: str) -> None:
        z = np.load(path)
        self.w1 = _aligned_copy(z["w1"])
        self.b1 = np.ascontiguousarray(z["b1"].astype(np.int16))
        self.w2 = np.ascontiguousarray(z["w2"])
        self.b2 = np.int32(int(z["b2"]))
        if (
            str(z["contract"]) != CONTRACT
            or self.w1.shape != (ROWS, H)
            or self.w2.shape != (N * (H + 1),)
            or self.b1.shape != (H,)
        ):
            raise ValueError("Weights and netconfig do not agree")
        self.acc = _aligned((zb.MAX_PLY + 18, 2, self.w1.shape[1] + 32), np.int32)
        layers = [z[k] for k in ("projection", "offset", "final")]
        if getattr(netconfig, "DEEP", 0):
            layers += [z[k] for k in ("deep", "deep_bias", "deep_out")]
        self.w2 = _aligned_copy(ze.pack(self.w1, self.w2, *layers))
        self.mode = 1 if self.blend == 0 else 2

    def load_psqt(self, path: str) -> None:
        z = np.load(path)
        self.tbl_mg = np.ascontiguousarray(z["mg"].astype(np.int32))
        self.tbl_eg = np.ascontiguousarray(z["eg"].astype(np.int32))

    # --- position handling ---------------------------------------------------------------------
    def set_position(self, fen: str) -> None:
        zb.set_fen(self.bd, self.st, fen)
        self.st[zb.ST_PLY] = 0
        h = zb.compute_hash(self.bd, self.st)
        # game history: keep the positions we have seen so repetition is detected
        if self.game_hashes and self.game_hashes[-1] == h:
            pass
        else:
            self.game_hashes.append(int(h))
        if len(self.game_hashes) > 600:
            self.game_hashes = self.game_hashes[-600:]
        hl = len(self.game_hashes) - 1
        self.st[zb.ST_HISTLEN] = hl
        for i, x in enumerate(self.game_hashes):
            self.hs[i] = x
        if self.mode >= 1:
            ze.nn_refresh(self.bd, self.acc, 0, self.w1, self.b1)

    def push_own_move(self, m: int) -> None:
        """Record the position after our move so the opponent's reply is checked for repetition."""
        if self.mode >= 1:
            ze.nn_push(self.bd, self.st, m, self.acc, 0, self.w1)
        if zb.make_move(self.bd, self.st, self.undo, self.hs, m):
            self.game_hashes.append(int(self.hs[self.st[zb.ST_HISTLEN] + 1]))
            zb.unmake_move(self.bd, self.st, self.undo, m)

    def _move_revisits_history(self, m: int) -> bool:
        """Check one legal root move against already-seen game positions."""
        self.st[zb.ST_PLY] = 0
        if not zb.make_move(self.bd, self.st, self.undo, self.hs, int(m)):
            return False
        child_hash = int(self.hs[int(self.st[zb.ST_HISTLEN]) + 1])
        half = int(self.st[zb.ST_HALF])
        zb.unmake_move(self.bd, self.st, self.undo, int(m))
        if half <= 0:
            return False
        # Equal Zobrist hashes include side/castling/EP state. Restricting to the
        # reversible window mirrors the recursive repetition detector.
        start = max(0, len(self.game_hashes) - half - 1)
        for h in self.game_hashes[start:-1]:
            if int(h) == child_hash:
                return True
        return False

    def _has_fresh_root_move(self, legal: list[int]) -> bool:
        for m in legal:
            if not self._move_revisits_history(int(m)):
                return True
        return False

    def new_game(self) -> None:
        self.game_hashes = []
        self.prev_move_score = None
        self.tt[:] = 0
        self.history[:] = 0
        self.cont[:] = 0
        self.caphist[:] = 0
        self.counter[:] = 0
        self.corr[:] = 0
        for k in ("corrnp", "corrcont", "pawnhist"):
            self._storage[k][:] = 0

    # --- search --------------------------------------------------------------------------------
    def search(
        self,
        fen: str,
        soft_ms: float,
        hard_ms: float,
        max_depth: int = 64,
        verbose: bool = False,
        avoid_revisit: bool = False,
        allow_rescue: bool = True,
    ) -> tuple[str, int, int]:
        t0 = time.perf_counter()
        if self.abort:
            raise RuntimeError("aborted")
        self.set_position(fen)
        generation = (int(self.sinfo[zs.SI_GEN]) + 1) & 0xFF
        self.sinfo[:] = 0
        self.sinfo[zs.SI_GEN] = generation
        self.sinfo[zs.SI_AVOID_REVISIT] = 1 if avoid_revisit else 0
        self.tinfo[0] = 0.0 if self.abort else t0 + hard_ms / 1000.0
        if zs.TM_FINISH:
            # not for the repetition rescue search, whose budget is already what is left over
            extend = not (self.abort or avoid_revisit) and allow_rescue
            self.tinfo[1] = (
                t0 + hard_ms * zs.TM_FINISH_EXT / 100.0 / 1000.0 if extend else 0.0
            )
        self.killers[:] = 0
        if zs.HISTAGE and not avoid_revisit:
            self.history[:] = self.history * zs.HISTAGE // 100
        if zs.ROOTORD:
            self._storage["rootn"][:] = 0
        if zs.TM_SCALE:
            soft_ms = min(soft_ms * zs.TM_SCALE / 100.0, hard_ms)
        self._storage["lowply"][:] = 0
        self.ss[:] = 0
        n = zb.gen_moves(self.bd, self.st, self.mvbuf[0], False)
        legal = []
        for i in range(n):
            m = int(self.mvbuf[0, i])
            if zb.make_move(self.bd, self.st, self.undo, self.hs, m):
                zb.unmake_move(self.bd, self.st, self.undo, m)
                legal.append(m)
        if not legal:
            raise RuntimeError("no legal moves")
        if len(legal) == 1:
            self.last_move = legal[0]
            self.last_info = {
                "depth": 0,
                "score_cp": None,
                "forced_move": True,
                "fallback": False,
                "iterations": [],
                "stats": {"nodes": int(self.sinfo[0]), "stop": 0},
            }
            return zb.move_to_uci(legal[0]), 0, 1
        best_move = legal[0]
        prev_best = 0
        stable = 0
        best_score = 0
        depth = 1
        prev_score = 0
        average = None
        last_depth = 0
        iterations = []
        instability = 0.0
        scores = []
        effort = {}
        effort_total = 0
        if zs.TM_FINISH:
            self.sinfo[zs.SI_FINISH_AT] = max(1, -(-len(legal) * zs.TM_FINISH // 100))
        while depth <= max_depth and not self.abort:
            iter_prev = prev_score
            window = zs.ASP_WINDOW if depth >= 5 else zs.INF
            alpha = max(-zs.INF, prev_score - window)
            beta = min(zs.INF, prev_score + window)
            if zs.ASPNEW and depth >= 5:
                window += min(30, average * average // 16000)
                alpha = max(-zs.INF, average - window)
                beta = min(zs.INF, average + window)
            fails = 0
            while True:
                self.sinfo[zs.SI_ROOT_BEST] = 0
                self.sinfo[zs.SI_BEST_NODES] = 0
                self.st[zb.ST_PLY] = 0
                search_n0 = int(self.sinfo[zs.SI_NODES])
                if zs.TM_FINISH:
                    self.sinfo[zs.SI_ROOT_DEPTH] = 0
                score = zs.negamax(
                    self._work,
                    max(1, depth - fails),
                    alpha,
                    beta,
                    self.mode,
                    self.acc,
                    self.w1,
                    self.w2,
                    True,
                    False,
                )
                if self.sinfo[zs.SI_STOP]:
                    break
                if zs.ASPNEW and (score <= alpha or score >= beta):
                    if score <= alpha:
                        beta = (alpha + beta) // 2
                        alpha = max(-zs.INF, int(score) - window)
                        fails = 0
                    else:
                        if zs.ASP_KEEP:
                            rb = int(self.sinfo[zs.SI_ROOT_BEST])
                            if rb != 0 and rb in legal:
                                best_move = rb
                                best_score = int(score)
                        beta = min(zs.INF, int(score) + window)
                        fails = min(3, fails + 1)
                    window += window // 2
                    continue
                if score <= alpha:
                    if zs.ASP_MID:
                        beta = (alpha + beta) // 2
                        fails = 0
                    alpha = max(-zs.INF, alpha - int(window * zs.ASP_MULT))
                    window = int(window * zs.ASP_MULT)
                    continue
                if score >= beta:
                    if zs.ASP_KEEP:
                        # proven better than the last round's move, even if the re-search
                        # with the wider window does not finish
                        rb = int(self.sinfo[zs.SI_ROOT_BEST])
                        if rb != 0 and rb in legal:
                            best_move = rb
                            best_score = int(score)
                    beta = min(zs.INF, beta + int(window * zs.ASP_MULT))
                    window = int(window * zs.ASP_MULT)
                    if zs.ASP_MID and fails < 3:
                        fails += 1
                    continue
                break
            rb = int(self.sinfo[zs.SI_ROOT_BEST])
            if self.sinfo[zs.SI_STOP]:
                # a root move that completed at this depth with a better score than the fallback is safe
                if rb != 0 and rb in legal and int(self.sinfo[zs.SI_ROOT_DEPTH]) >= 1:
                    best_move = rb
                    best_score = int(self.sinfo[zs.SI_ROOT_SCORE])
                break
            if rb != 0 and rb in legal:
                best_move = rb
                best_score = int(score)
            prev_score = int(score)
            average = prev_score if average is None else (average + prev_score) // 2
            last_depth = depth
            elapsed = (time.perf_counter() - t0) * 1000.0
            iterations.append(
                {
                    "depth": depth,
                    "move": zb.move_to_uci(best_move),
                    "score_cp": best_score,
                    "nodes": int(self.sinfo[0]),
                    "ms": round(elapsed, 3),
                }
            )
            if verbose:
                pv = zs.find_pv(self.bd, self.st, self.undo, self.hs, self.tt)
                print(
                    f"d{depth} s={score} n={int(self.sinfo[zs.SI_NODES])} t={elapsed:.0f}ms nps={int(self.sinfo[zs.SI_NODES]) / max(elapsed, 1) * 1000:.0f} pv={' '.join(pv)}"
                )
            if abs(score) > zs.MATE_BOUND and depth >= 4 and not self.pondering:
                break
            changed = best_move != prev_best
            prev_best = best_move
            stable = 0 if changed else stable + 1
            # Redistribute rather than spend more: a best move that just changed or a score that
            # fell sharply earns another iteration; a move stable for several iterations stops early.
            dropped = depth >= 6 and iter_prev - int(score) >= 50
            if zs.TM_STABILITY:
                instability = instability * 0.5 + (1.0 if changed else 0.0)
            if dropped and not zs.TM_FALL:
                factor = 1.2
            elif zs.TM_STABILITY:
                factor = min(1.35, 0.35 + 0.65 * instability)
            elif changed:
                factor = 1.0
            else:
                factor = 0.5 if stable < 3 else 0.4
            if zs.TM_EFFORT and rb != 0:
                # best-move nodes against all nodes of the successful searches of this move
                effort[rb] = effort.get(rb, 0) + int(self.sinfo[zs.SI_BEST_NODES])
                effort_total += int(self.sinfo[zs.SI_NODES]) - search_n0
            if depth >= TM_NODE_MIN_DEPTH:
                # share of the last search spent under the best move: a dominant best move
                # needs less confirmation, a contested root deserves more time
                searched = int(self.sinfo[zs.SI_NODES]) - search_n0
                if searched > 0:
                    frac = int(self.sinfo[zs.SI_BEST_NODES]) / searched
                    if zs.TM_EFFORT and effort_total > 0:
                        frac = effort.get(best_move, 0) / effort_total
                    factor *= min(
                        TM_NODE_MAX,
                        max(TM_NODE_MIN, (TM_NODE_BASE - frac) * TM_NODE_MULT),
                    )
            if zs.TM_FALL:
                scores.append(int(score))
                if depth >= 6 and abs(score) < zs.MATE_BOUND:
                    refs = [iter_prev] + scores[-4:-3]
                    if self.prev_move_score is not None:
                        refs.append(self.prev_move_score)
                    fall = max(
                        [r - int(score) for r in refs if abs(r) < zs.MATE_BOUND] + [0]
                    )
                    factor *= min(1.6, 1.0 + max(0, fall - 10) / 100.0)
                    if zs.TM_RISE and fall == 0:
                        # better than every earlier score it is compared with
                        rise = min(int(score) - r for r in refs)
                        factor *= 1.0 - min(zs.TM_RISE, max(0, rise - 5)) / 100.0
            limit = soft_ms * factor
            if elapsed > limit:
                break
            depth += 1
        self.st[zb.ST_PLY] = 0
        self.last_move = best_move
        normal_nodes = int(self.sinfo[zs.SI_NODES])
        normal_info = {
            "depth": last_depth,
            "score_cp": best_score,
            "forced_move": False,
            "fallback": last_depth == 0,
            "iterations": iterations,
            "partial_iteration_used": bool(
                self.sinfo[zs.SI_STOP] and rb != 0 and rb in legal
            ),
            "stats": {
                "nodes": normal_nodes,
                "stop": int(self.sinfo[zs.SI_STOP]),
                "seldepth": int(self.sinfo[zs.SI_SELDEPTH]),
            },
        }
        self.last_info = normal_info
        if zs.TM_FALL and not avoid_revisit and last_depth > 0:
            self.prev_move_score = best_score

        # Normal path is untouched. Only spend extra work when the completed
        # search actually wants to revisit history while it believes we are
        # clearly ahead. Immediate third repetitions already score as draws in
        # negamax, so this targets the earlier (second-occurrence) cycle.
        if (
            ANTI_REPEAT
            and allow_rescue
            and not avoid_revisit
            and last_depth >= ANTI_REPEAT_MIN_DEPTH
            and best_score >= ANTI_REPEAT_MIN_SCORE
            and int(self.st[zb.ST_HALF]) >= 4
            and self._move_revisits_history(best_move)
            and self._has_fresh_root_move(legal)
        ):
            remaining_ms = max(0.0, (self.tinfo[0] - time.perf_counter()) * 1000.0)
            rescue_hard = min(ANTI_REPEAT_MAX_MS, remaining_ms * 0.8)
            if rescue_hard >= 12.0:
                rescue_soft = max(8.0, rescue_hard * 0.55)
                rescue_depth = min(ANTI_REPEAT_MAX_DEPTH, last_depth)
                normal_move, normal_score, normal_depth = (
                    best_move,
                    best_score,
                    last_depth,
                )
                rt0 = time.perf_counter()
                rmove_uci, rscore, rdepth = self.search(
                    fen,
                    rescue_soft,
                    rescue_hard,
                    max_depth=rescue_depth,
                    verbose=False,
                    avoid_revisit=True,
                    allow_rescue=False,
                )
                rescue_ms = (time.perf_counter() - rt0) * 1000.0
                rescue_nodes = int(self.sinfo[zs.SI_NODES])
                rmove = self.last_move
                accepted = (
                    rdepth >= ANTI_REPEAT_MIN_DEPTH
                    and rscore >= ANTI_REPEAT_RESCUE_FLOOR
                )
                selected_move = rmove if accepted else normal_move
                selected_score = int(rscore) if accepted else int(normal_score)
                selected_depth = int(rdepth) if accepted else int(normal_depth)
                self.last_move = selected_move
                self.sinfo[zs.SI_NODES] = normal_nodes + rescue_nodes
                self.last_info = dict(normal_info)
                self.last_info["anti_repeat"] = {
                    "triggered": True,
                    "accepted": bool(accepted),
                    "normal_move": zb.move_to_uci(normal_move),
                    "normal_score_cp": int(normal_score),
                    "normal_depth": int(normal_depth),
                    "rescue_move": rmove_uci,
                    "rescue_score_cp": int(rscore),
                    "rescue_depth": int(rdepth),
                    "rescue_nodes": rescue_nodes,
                    "rescue_ms": round(rescue_ms, 3),
                }
                self.last_info["stats"] = dict(normal_info["stats"])
                self.last_info["stats"]["nodes"] = normal_nodes + rescue_nodes
                return zb.move_to_uci(selected_move), selected_score, selected_depth

        self.last_info["anti_repeat"] = {"triggered": False, "accepted": False}
        return zb.move_to_uci(best_move), best_score, last_depth


# Time management: expected moves left shrinks with game ply, floored at TM_MOVES_MIN.
TM_MOVES_BASE = 32
TM_MOVES_MIN = 14
TM_INC_FRACTION = 0.9
# Node-fraction scaling of the soft limit (applied from TM_NODE_MIN_DEPTH on)
TM_NODE_MIN_DEPTH = 8
TM_NODE_BASE = 1.5
TM_NODE_MULT = 1.4
TM_NODE_MIN = 0.6
TM_NODE_MAX = 1.6


def budget(
    time_left_ms: int, increment_ms: int = 500, ply: int = 0
) -> tuple[float, float]:
    """Soft/hard budgets in ms. Keeps a reserve so the clock never runs out."""
    tl = max(time_left_ms - 150, 50)
    moves_left = max(TM_MOVES_MIN, TM_MOVES_BASE - ply // 4)
    soft = tl / moves_left + increment_ms * TM_INC_FRACTION
    soft = min(soft, tl * 0.25)
    hard = min(tl * 0.4, soft * 4.0)
    if tl < 3000:
        soft = min(soft, tl * 0.08)
        hard = min(hard, tl * 0.2)
    return max(soft, 5.0), max(hard, 10.0)
