"""Freeze the cases, exact engine input and a single history intervention."""

from collections import Counter, defaultdict
import difflib
import random
import shutil
from pathlib import Path
import sys

import chess
import chess.pgn

from screen import CPUS, HARD_MS, NET, ORACLE_DEPTHS, PIN, PROBE_DEPTH, ROOT, SEED, SF, read, reconnect, rows, sha, write


def unique_replace(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new)


def fresh_losses(repo, old, prior, rng):
    used = {int(r["game"].removeprefix("azure-net4-"))
            for r in old if r["game"].startswith("azure-net4-")}
    used.update(r["game"] for r in prior)
    saved = defaultdict(list)
    for row in rows(repo / "analysis/sage_replay_scores.csv"):
        if row["tag"] == "sf_v4_ft" and row["mode"] == "sample":
            saved[int(row["idx"]) - 100000].append(row)
    cases = []
    for row in rows(repo / "analysis/mistakes.csv"):
        game = int(row["idx"])
        if ((row["tag"], row["who"], row["kind"]) != ("sf_v4_ft", "sage", "decisive")
                or game in used or int(row["pre_cp"]) <= -100 or not row["post_pv"]):
            continue
        board = chess.Board(row["fen"])
        if board.legal_moves.count() < 2 or board.is_game_over():
            continue
        board.push_uci(row["uci"])
        reply = chess.Move.from_uci(row["post_pv"].split()[0])
        assert reply in board.legal_moves
        if board.is_capture(reply) or reply.promotion or board.gives_check(reply):
            continue
        cases.append(dict(group="loss", game=f"azure-net4-{game}", fen=row["fen"], played=row["uci"],
                          phase=row["phase"], quiet_reply=reply.uci(), old_loss_cp=int(row["loss"]),
                          prefix=reconnect(saved[game], row["fen"])))
    assert len({r["game"] for r in cases}) == len(cases)
    rng.shuffle(cases)
    return cases[:12], Counter(case["phase"] for case in cases)


def fresh_controls(pgns, rng):
    pools = {chess.WHITE: defaultdict(list), chess.BLACK: defaultdict(list)}
    for pgn in pgns:
        with pgn.open(encoding="utf-8-sig") as stream:
            while game := chess.pgn.read_game(stream):
                assert not game.errors
                header = game.headers
                assert {header["White"], header["Black"]} == {"combined", "pin"}, dict(header)
                side = header["White"] == "combined"
                if header["Result"] not in ("1/2-1/2", "1-0" if side else "0-1"):
                    continue
                board = game.board()
                opening = board.fen()
                prefix = []
                eligible = []
                for move in game.mainline_moves():
                    if (board.turn == side and 24 <= board.fullmove_number <= 44
                            and len(prefix) >= 16 and board.legal_moves.count() >= 2
                            and not board.is_check() and len(board.piece_map()) >= 12):
                        eligible.append(dict(group="fresh-control", game=f"occupancy-round-{header['Round']}",
                                             fen=board.fen(), played=move.uci(),
                                             prefix=prefix.copy(), result=header["Result"], opening=opening))
                    prefix.append(board.fen())
                    board.push(move)
                if eligible:
                    pools[side][opening].append(rng.choice(eligible))
    controls = []
    seen = set()
    for side in chess.COLORS:
        openings = sorted(pools[side])
        rng.shuffle(openings)
        selected = [opening for opening in openings if opening not in seen][:6]
        seen.update(selected)
        controls.extend(rng.choice(pools[side][opening]) for opening in selected)
    return controls


def prepare(repo, prior, old, occupancy, stockfish):
    rng = random.Random(SEED)
    assert sha(stockfish) == SF
    old_cases = read(old)
    lots, population = fresh_losses(repo, old_cases, read(prior), rng)
    pgns = sorted((occupancy / "evidence").glob("cpu*/match.pgn"))
    fresh = fresh_controls(pgns, rng)
    prior_controls = [dict(case, group="prior-control") for case in old_cases if case["group"] == "control"]
    assert len(lots) == len(prior_controls) == len(fresh) == 12
    for group in (lots, prior_controls, fresh):
        rng.shuffle(group)
    cases = [case for lane in range(len(CPUS)) for group in (lots, fresh, prior_controls)
             for case in group[lane * 2:lane * 2 + 2]]
    assert len({chess.Board(case["fen"]).board_fen() for case in cases}) == len(cases)
    for case in cases:
        board = chess.Board(case["fen"])
        assert board.is_valid() and chess.Move.from_uci(case["played"]) in board.legal_moves

    manifest = occupancy / "evidence/plan.json"
    source = occupancy / "engines/combined"
    expected = {name: digest for name, digest in read(manifest)["files"]["combined"].items()
                if Path(name).suffix in (".npz", ".py")}
    assert expected["weights.npz"] == NET
    (ROOT / "raw").mkdir()
    for arm in ("pin", "candidate", "probe"):
        (ROOT / "engines" / arm).mkdir(parents=True)
        for name, digest in expected.items():
            assert sha(source / name) == digest
            shutil.copyfile(source / name, ROOT / "engines" / arm / name)

    original = (source / "zsearch.py").read_text(encoding="utf-8")
    anchor = "        tt_store(tt, key, best_move, best, depth, flag, ply, sinfo[SI_GEN], raw)\n"
    modified = unique_replace(original, anchor, """        # Quiet PV moves proved useful even though they did not cut off.
        if flag == TT_EXACT and not is_root and depth >= 3 and (best_move & (F_CAPTURE | M_PROMO)) == 0:
            fr = best_move & M_FROM
            to = (best_move & M_TO) >> 7
            pt = bd[fr] * 120 + to
            bonus = max(50, min(HIST_BONUS_MULT * depth - HIST_BONUS_SUB, HIST_BONUS_MAX)) // 2
            hist_update(history, side, fr * 120 + to, bonus)
            if prev_pt >= 0:
                hist_update(cont, prev_pt, pt, bonus)
            if prev2_pt >= 0:
                hist_update(cont, prev2_pt, pt, bonus)
""" + anchor)
    probe = unique_replace(modified, "SI_SIZE = 12\n", "SI_PV_HISTORY_UPDATES = 12\nSI_SIZE = 13\n")
    probe = unique_replace(probe, "            fr = best_move & M_FROM\n",
                           "            sinfo[SI_PV_HISTORY_UPDATES] += 1\n            fr = best_move & M_FROM\n")
    for arm, content in (("candidate", modified), ("probe", probe)):
        (ROOT / "engines" / arm / "zsearch.py").write_text(content, encoding="utf-8", newline="\n")
        diff = difflib.unified_diff(original.splitlines(keepends=True), content.splitlines(keepends=True),
                                   fromfile="a/sage_epyc/zsearch.py", tofile="b/sage_epyc/zsearch.py")
        (ROOT / f"{arm}.patch").write_text("".join(diff), encoding="utf-8", newline="\n")
    write("cases.json", cases)
    write("plan.json", dict(
        seed=SEED, source=PIN, reference="Net 4 incremental pawn key and occupancy masks", net=NET,
        reference_manifest_sha256=sha(manifest), cases_sha256=sha(ROOT / "cases.json"),
        runner_sha256=sha(ROOT / "screen.py"), prepare_sha256=sha(Path(__file__)),
        summary_sha256=sha(ROOT / "summarize.py"), stockfish_sha256=SF,
        engines={arm: {name: sha(ROOT / "engines" / arm / name) for name in expected}
                 for arm in ("pin", "candidate", "probe")},
        cpus=CPUS, engine_threads=1, hash_mib=128, repetitions=2,
        history_prime_depth=8, history_prime_last_own_turns=3, hard_ms=HARD_MS, soft_ms=10 * HARD_MS,
        probe_depth=PROBE_DEPTH, oracle_threads=1, oracle_hash_mib=64, oracle_depths=ORACLE_DEPTHS,
        allow_rescue=False, candidate="Half fail-high bonus for a quiet exact PV best move below root at depth >=3",
        cases="12 quiet-refutation Azure losses from previously unused game ids, 12 fresh occupancy-match "
              "draw/win controls across unique openings, and 12 prior history-screen routine regression controls.",
        population=population, schedule="ABBA on even lanes and BAAB on odd lanes, reverse case order on repeat",
        advance="At least two repeatable >=30cp gains at both oracle depths on fresh Azure losses, at most "
                "one repeatable >=30cp regression across all cases, net >=2 per repetition, "
                "and median completed depth-14 cumulative node cost <=5%.",
        input_hashes={p.name: sha(p) for p in (old, prior, repo / "analysis/mistakes.csv",
                                             repo / "analysis/sage_replay_scores.csv")},
        control_pgns={p.parent.name: sha(p) for p in pgns}))
    print("Frozen plan and 36 cases:", sha(ROOT / "plan.json"), dict(population), flush=True)


if __name__ == "__main__":
    prepare(*(Path(arg).resolve() for arg in sys.argv[1:]))
