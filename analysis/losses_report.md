# Why Sage loses to taha_v9: Stockfish analysis of recorded games

Data: `~/sage/results/cloud_sf_{v2,v3,v3w,v4}_ft_vs_taha.pgn` (10s+0.1s, UHO_Lichess_4852 unbalanced book, colours reversed per opening).
Stockfish 19 (official `stockfish-linux-x86-64-universal`), Threads=1, depth 16 on every position of every game (1,502 games), then depth 20 + PV on every candidate mistake (9,673).
Sage variants analysed (all four share byte-identical search/eval code; only `weights.npz` differs):

| variant | result vs taha (fastchess) | games analysed | Sage losses | draws | wins |
|---|---|---|---|---|---|
| sf_v2_ft | -140 Elo (+66 =115 -219) | 400 | 219 | 115 | 66 |
| sf_v3_ft | -96 Elo (+73 =146 -181) | 400 (one game dropped, see caveats) | 181 | 146 | 72 |
| sf_v3w_ft | -72 Elo (+88 =142 -170) | 400 | 170 | 142 | 88 |
| sf_v4_ft | -52 Elo (+86 =169 -145, final 400) | first 303 games (match was still running) | 112 | 130 | 61 |

Totals: 682 Sage losses (all analysed), 533 draws, 287 Sage wins. Every loss is by checkmate; 397 draws are 3-fold, 71 are 50-move, 51 insufficient material.

Files in `/Users/zainsykes/Sage/analysis/`:
- `mistakes.csv` (2,570 rows): per-mistake data. `kind` = `decisive` (682, one per lost game; 1 `biggest_drop_no_single_decisive`), `biggest_drop` (538, extra rows when the biggest drop is a different move), `draw_blown_advantage` (338), `taha_mistake_in_sage_win` / `_draw` (1,012). Columns: FEN, Sage move, SF best, pre/post eval (cp, Sage POV, depth 20), loss, phase, type, clock, time spent, SF PVs.
- `decisive_phase_type_counts.csv`, `games_summary.csv`, `sage_replay_scores.csv` (Sage's own re-search scores vs Stockfish), `data_intermediate/` (raw SF evals per game, deep.json, replay jsons, log stats), `scripts/` (everything needed to reproduce).

## 1. Headline findings

1. **The gap is evaluation quality, not search depth or time.** Sage searches deeper than taha at the same time (median depth 14-15 vs 13-14 in the fastchess logs; 13.7 vs 12.7 when both are re-run on identical positions with identical clocks) and at the same nps, yet plays ~17% worse by average centipawn loss (ACPL 14.8 vs 12.7 per move, depth-16 SF; blunders >=100 cp: 2.98 vs 2.38 per 100 moves). The excess is spread evenly over opening, middlegame and endgame (+22%, +14%, +18% ACPL).
2. Sage's net is small: HalfKP-style 6,144 x 256 with 8 king buckets, 3 MB, trained on ~105M positions (3-4 epochs). taha_v9's net is 12,288 x 1,024 with 16 king buckets, SCReLU, 25 MB, 262M examples. taha_v9 reaches the same nps (524k vs 530k nodes/s incl. qnodes) with the 4x wider net, so width is affordable in this framework.
3. Evidence that nets (not search) drive the result: v2 -> v4 changed only the weights and moved the match from -140 to -52 Elo, with ACPL 16.3 -> 13.2.
4. **55% of decisive mistakes (373/682) are quiet, non-tactical evaluation errors** (no material swing within 6 plies of Stockfish's refutation). 27-37% of decisive positions are repeated by Sage when replayed; only about a quarter of those are fixed by 4x thinking time. 
5. Time trouble and draw handling are **not** weaknesses (details in sections 4 and 7).

## 2. Counts: decisive mistake by phase and type (682 lost games)

Definition: first Sage move with a depth-20 eval drop >= 100 cp that lands at <= -100 cp (Sage POV). 681 games have one; 1 game falls back to its biggest drop.
Phase: opening = ply <= 20 (counted from the book position, which is the PGN start); endgame = queens off or <= 13 points of non-pawn material (both sides, N=B=3, R=5, Q=9); else middlegame. Types are heuristic labels (see caveats).

| type | opening | middlegame | endgame | total | share |
|---|---|---|---|---|---|
| positional eval drift (quiet, no material swing) | 46 | 186 | - | 232 | 34.0% |
| queen trade into worse endgame | - | 6 | - | 6 | 0.9% |
| endgame defence/drift (quiet) | - | - | 141 | 141 | 20.7% |
| tactical: loses material within 6 plies | 47 | 117 | 43 | 207 | 30.4% |
| tactical: missed forcing move (SF best is capture/check/promotion, Sage's isn't, loss >= 150) | 3 | 16 | 9 | 28 | 4.1% |
| tactical: allows mate | - | - | 2 | 2 | 0.3% |
| passed pawn (opponent passer reaches rank 5-6+/promotes in PV) | 1 | 15 | 22 | 38 | 5.6% |
| king safety (heuristic) | 4 | 23 | - | 27 | 4.0% |
| pawn endgame | - | - | 1 | 1 | 0.1% |
| **total** | **101 (14.8%)** | **363 (53.2%)** | **218 (32.0%)** | **682** | |

Other facts:
- Median ply of the decisive mistake is 43 (IQR 28-63); mean drop 200 cp (458 are 100-199, 177 are 200-399, 47 are >= 400).
- In 382/682 (56%) Sage was already <= -100 before the "decisive" move (mean pre-eval -160). 277/682 losses (41%) start from a book position that is already <= -100 for Sage. The 300 "turning points" (pre-eval > -100) split: middlegame 162, endgame 97, opening 41; positional drift 100, loses material 92, endgame drift 63, passed pawn 17, missed forcing 16, king safety 10.
- Variants: opening share is 16% (v2), 11% (v3), 13% (v3w), 21% (v4); the type mix is similar across variants, v4 simply has fewer losses.
- Sage had >= +1.5 at some point in 68/682 losses (10%) and >= +1.0 in 157 (23%).
- Moves: 84% of decisive moves are quiet (14% captures, 2% checks); pawn 162, rook 151, knight 104, queen 94, bishop 91, king 80 (kings are over-represented in endgame drift: 33).
- Of the 207 "loses material" cases only 30 (14%) are a plain hanging piece (static capture-only analysis wins >= 150 cp). In 111 the refutation starts with a quiet or forcing non-capture (fork, pin, discovered attack, mate threat), in 66 with a capture that is not statically winning. So these are short combinations, not blunders into one-move captures.

Contrast, taha_v9's mistakes (loss >= 150 at depth 20) in the 820 games Sage won or drew (1,012 of them): opening 3%, middlegame 52%, endgame 44%; hangs 269, drift 174, endgame drift 150, passed pawn 120, king safety 95, mate 90, missed forcing 77, failed conversion 31. taha's errors are more often attack/king/passed-pawn races; Sage's are quieter. Only 3% of taha's big mistakes occur in the first 20 plies against 15% of Sage's decisive mistakes.

## 3. Top 5 recurring patterns, with positions

(eval = depth-20 SF, Sage POV, cp. "Sage re-search" = Sage re-run on the FEN with the original clock budget (~0.25 s) and with a ~1 s budget; its score is from its own side-to-move POV.)

### P1. Quiet middlegame moves that Sage rates as fine but are -2 or worse (232; plus 141 in endgames)
Sage's own search score is positive or ~0 while SF says the move loses 1.8-2.6 pawns, and a 1 s search (depth 16-25) repeats the move. This is an evaluation blind spot, not a horizon effect.
- `r4rk1/p1p1bp1p/8/1p2PNp1/2p1P3/P1NqPRP1/1P1n3P/1R1Q2K1 b - - 4 22` (v4, g52, ply 31). Sage `Bc5`, SF `Rae8`. 0 -> -260. Sage's score +81 (d14), still +70 at d16 with 1 s. Refutation `f3f2` and `Nb1/Qh5` kingside attack.
- `r3k2r/3b1p1p/1qn1p3/3pP2P/2pP4/2P2N1R/p1P1BPP1/R1Q2K2 w kq - 0 19` (v3w, g147, ply 23). Sage `Nh2`, SF `h6`. +34 -> -210. Sage score +202 (d13), +173 (d15).
- `8/1p5p/2r1k2p/4p2P/2P1p3/Q3P3/5q2/1K1R4 w - - 6 44` (v3, g339, ply 79). Sage `Qb3`, SF `Qa5`. 0 -> -201. Sage's score is 0 even at depth 25.

### P2. Endgame defence and drawish-material overconfidence (141 decisive; the endgame eval error is larger than middlegame, section 6)
Bishop-versus-bishop and blocked-pawn endgames, rook plus minor piece endgames, king placement.
- `5k2/8/1pb5/p1p1p1p1/P3p1Pp/1P2P2P/4BP2/6K1 w - - 0 51` (v3, g259, ply 88). Sage `Bc4`, SF `Kf1` (the king must go to the centre). 0 -> -420. Sage -22 (d26), -98 (d34).
- `8/3bk3/5n2/3p1p1p/3Pp3/4P3/3K4/4BB2 w - - 0 40` (v3, g332). Sage `Ba6`, SF `Bg3`. -53 -> -221.
- `8/P4p2/2b4p/6p1/6P1/4k2P/4B3/5K2 b - - 2 78` (v2, g29, ply 141). Sage `f6`, SF `Bb7`. -34 -> -670.
- Aggregate: with one bishop each on opposite colours Sage's search score exceeds SF's verdict by +68 cp on average (37% of positions >= +100) vs +19 cp for taha on the same positions.

### P3. Short tactical combinations after a quiet move (207 loses material, 28 missed forcing move; 34% of all decisive mistakes)
Material loss appears within 2-6 plies of SF's refutation, almost always starting with a non-capture. 4x time fixes about a quarter.
- `4rk2/pp1b2pQ/3n3p/3p1pqP/2r5/2N5/PP3PP1/1B1R1RK1 w - - 4 24` (v2, g26, ply 32). Sage `Nxd5`, SF `Qg6`. -11 -> -474 (`Rc4-g4` wins). Sage's replay avoids it at 0.25 s and 1 s.
- `8/5pk1/5qp1/7p/2r1pQ2/6P1/5PP1/4R1K1 w - - 38 68` (v2, g179, ply 119). Sage `Rxe4?`, SF `Qxf6+`. 0 -> -650. Sage still scores -77/-105 after searching to depth 13/24, so it misjudges the position even at depth 24.
- `r3k1r1/3qp1bp/2p1Nnp1/pp6/1n4p1/1PNP2B1/1PP1Q2P/R2K1R2 b q - 9 19` (v2, g57, ply 24). Sage `Rf8`, SF `Bh6`. -5 -> -203 (`Ng7+` fork line). Repeated at 1 s.

### P4. Opening/book-exit mistakes (101; 15% of decisive mistakes vs 3% for taha)
taha spends much more time here (0.37 s/move vs 0.26 s for plies 1-20, section 4) and has lower opening ACPL (11.1 vs 13.5).
- `2kr2r1/1b1pp2p/pq3n2/1p6/5P2/1P1PN3/P2PQ1PP/R1B2R1K b - - 0 18` (v3w, g114, ply 20). Sage `Rxg2`, SF `Nd5`. **+356 -> -362**, a 718 cp swing from a winning position. Sage's score +204 (d15), +199 at 1 s (Sage thinks the rook sacrifice works).
- `rn2k2r/1b1qbppp/p7/1p1pP3/2pNn3/P1N5/1PB2PPP/R1BQ1RK1 w kq - 3 14` (v2, g115, ply 12). Sage `Bh6`, SF `Qf3`. +86 -> -147. Replay at 1 s avoids it.
- `r3k2r/pp3p1p/4ppB1/3p4/1n1P4/q1N2N2/2PQ1PPP/1K1R3R b kq - 0 15` (v2, g127, ply 14). Sage `fxg6` (wrong recapture), SF `hxg6`. +73 -> -141. Sage thinks +138/+175.

### P5. Collapse from a winning or better position (68 losses had Sage >= +1.5 earlier; 157 draws where Sage had >= +1.5 and then dropped >= 1.0)
Mostly tactical oversights and fumbled endgame technique (rook and minor-piece endings with passed pawns; 108 conversion errors).
- `2r1r3/3n3Q/pk1Bpp2/1p2n2P/4P1p1/2p5/2q1BPP1/R2R2K1 w - - 4 40` (v2, g251, ply 63). Sage `Bf1`, SF `Bxe5`. **+614 -> -578**.
- `1r2r1k1/p4p1p/1n2qPp1/1p2p1B1/1Pp1N3/3nQ3/P4PPP/3R1RK1 w - - 3 24` (v3, g218, ply 35). Sage `Qg3`, SF `Rxd3`. +653 -> -186.
- `8/R6P/6nk/P1p5/1p6/1K3P2/1P6/5r2 w - - 12 55` (v3, g41, ply 95, draw). Sage `Ka4`, SF `a6`. +466 -> +48.

King safety (27) and passed pawns (38) are minor patterns: e.g. `3k1bnr/p4ppp/1p2p3/2p1B3/q3N3/8/1PP1QPPP/4KR2 w - - 0 14` (v2 g157; Sage `b4`, SF `Qf3`, 0 -> -274) and `8/b7/P7/1R1p2p1/1P1Pkp1p/4pN1P/6PK/2r5 w - - 2 55` (v3 g286, ply 94; Sage `Nxg5+?`, SF `Rb7`, -11 -> -517, mutual passed-pawn race).

## 4. Time and depth

PGN has only per-move times (`{/0 0.450s}`); there are no eval or depth comments (engines emit no UCI `info`). Depth/nodes come from engine stderr in the `.log` files (not attributable to a game or ply, only to an engine and, for taha, to its own move number) and from my re-runs.

| | Sage | taha_v9 |
|---|---|---|
| mean time per move, PGN, opening (plies 1-20) | 0.261 s | **0.366 s** |
| middlegame | 0.221 s | 0.210 s |
| endgame | 0.158 s | 0.136 s |
| ply 0-19 / 20-39 / 40-59 / 60-79 / 80+ | 0.26 / 0.27 / 0.27 / 0.23 / 0.18... | 0.37 / 0.30 / 0.24 / 0.18 / 0.12... |
| fastchess log, median depth (v2/v3/v3w/v4) | 14 / 15 / 14 / 15 | 13 / 13 / 13 / 14 |
| fastchess log, mean nodes per move | 95k-119k | 78k-88k (+q) |
| nps | 470k-596k | 524k-596k (incl. qnodes) |
| depth at ~0.25 s on identical positions (re-run): opening / middle / end | 13.5 / 13.3 / 14.1 | 13.1 / 12.6 / 12.6 |
| mean clock left at game end (approx.) | 3.24 s | 3.37 s |
| searches stopped by hard limit | 85-93 per ~27k (0.3%) | 5.6% marked aborted |

- No time trouble: Sage's lowest clock averages 2.7 s; 4 of 1,502 games dipped below 1 s (taha 0). At the decisive move Sage's clock averaged 6.3 s and only 7/682 mistakes happened below 2 s.
- Decisive moves are not rushed: Sage spent 0.28 s on average on them (opening 0.30, middlegame 0.29, endgame 0.25) which is longer than its phase averages (0.26/0.22/0.16). Its search already sees these positions as unstable and still fails.
- Blunder rate (loss >= 100, |eval| <= 500) by time spent: Sage 1.8% (<0.1 s), 2.7% (0.1-0.2), 3.7% (0.2-0.3), 4.8% (0.3-0.5), **5.9% (>= 0.5 s)**; taha 1.9, 2.1, 3.0, 3.2, 1.9%. In the positions where Sage extends its think time, it is 3x as likely to blunder as taha.
- Both engines leave ~3.3 s of 10 s unused at the end; taha front-loads its time (0.37 s on opening moves).
- Replaying the 682 decisive positions: at the real budget (depth ~13.7) Sage still plays a >= 100 cp loser in 37% (285 play the very same move). With ~4x the time (depth ~17.9) that is 27% (189 same move). Of the repeated-error positions, 73% persist at 4x time, so most errors are not horizon problems. Fix rate with 4x time by type: loses-material 36% -> 26%, drift 38% -> 26%, endgame drift 33% -> 25%.

## 5. Sage's eval vs Stockfish (misjudgement patterns)

Method: re-ran Sage (same variant, cold hash, original clock) on every Sage-to-move position of 120 random games (8,825 positions; 8,325 with a real search score) and compared its search score with SF's depth-16 verdict of the position after Sage's chosen move. For a baseline, taha_v9 was run on 3,983 of the same positions with the same clocks; compared below on the 3,807 positions where both searched (>= depth 2). Err = Sage's (or taha's) score minus SF's verdict (positive = optimistic). Caveat: SF cp and net cp are not identical scales, hence taha as baseline. Sage scores are capped at +/-1500.

| subset | Sage mean err | taha mean err | Sage mean abs err | taha mean abs err | Sage share err >= +100 | taha |
|---|---|---|---|---|---|---|
| all | **+63** (median +32) | +27 (median +11) | 118 | 105 | 29.6% | 24.5% |
| 11+ pieces | +27 | +4 | 49 | 44 | 9.2% | 4.6% |
| 7-10 pieces | +56 | +21 | 97 | 94 | 29.1% | 22.1% |
| 4-6 pieces | +68 | +37 | 122 | 116 | 36.4% | 33.7% |
| 1-3 pieces | **+93** | +37 | 189 | 152 | 37.8% | 30.9% |
| queens on | +39 | +2 | 98 | 92 | 20.7% | 15.3% |
| no queens | **+92** | +57 | 143 | 121 | 40.1% | 35.4% |
| one bishop each, opposite colours | **+68** (n=1035) | +19 (n=542) | 109 | 96 | 37% | - |

- On identical positions Sage's scores are higher than taha's by +29 cp on average (median +17); correlation 0.98. Sage is consistently more optimistic about its own prospects, most in queenless and sparse positions and in opposite-colour-bishop endings.
- When Sage repeats a decisive blunder (285 cases) its own search score is on average -124 while SF gives -370 for that move (Sage underestimates the damage by about 2.5 pawns); 28% of the time it rates the move >= -50.
- Variants differ: mean err +59 (v2), +70 (v3), +35 (v3w), +23 (v4), consistent with the Elo ordering v4 > v3w > v3 > v2 only partly (v3w has the largest share <= -100).
- Replayed Sage moves on these positions have ACPL 19.5 vs taha 19.0 (cold hash, static positions), so the gap is smaller in isolated positions than over whole games (14.8 vs 12.7). That is consistent with errors compounding (Sage's mistakes lead to harder positions) and with taha having a bit better time use in the opening.
- Large positive errors at |score| > 1000 are mostly cp-scale differences (Sage 1400-2000, SF ~900), not real errors.
- One thing I could not measure: per-move Sage depth by phase from the games (not in PGN/log), so those numbers come from the re-run.

## 6. Prioritised fixes and expected impact

Impact estimates are my judgement, not measurements; the only measured links are the ones stated in section 1 and 4.

1. **Eval net: width, king buckets, data (highest impact; a plausible +30 to +80 Elo, the gap is -52 to -140).**
   - Widen the accumulator from 256 to at least 512, ideally 1024 (taha does 1,024 with SCReLU at the same nps), 16 king buckets (taha) instead of 8, and train SCReLU if Sage still uses clipped ReLU. Check the incremental update cost first (taha's search spends 405k nps of main nodes on the wider net).
   - Train on more positions (taha 262M examples, 32k updates vs Sage ~105M positions over 3-4 epochs) and keep the lichess-eval data. The v2 -> v4 trend (-140 -> -52 Elo with search unchanged) says more/better net training is still paying off.
2. **Targeted hard-example data from these games (+10 to +25 Elo guess).** `sage_replay_scores.csv` and `mistakes.csv` give ~8k positions with Sage score vs SF d16 and 682 decisive positions with SF best moves/PVs. Label with depth >= 20 SF and add (weighted) to training. Prioritise: queenless and <= 6-piece positions (mean abs error 143-189 cp), opposite-colour bishops (+68 cp bias, should be pulled toward 0 for the weaker side), bishop endings with blocked pawns (P2), and rook plus minor piece endings. The 32% of decisive mistakes in endgames and the +93 cp optimism at 1-3 pieces both point there.
3. **Use the 682 decisive positions as a fast regression benchmark for search/net changes (low cost, high value).** Baseline at 0.25 s: 285/682 repeat the exact blunder and 253 (37%) lose >= 100 cp vs SF; at 1 s: 189 and 185 (27%). A change that lowers these without lowering nps is real progress, far cheaper than 400-game matches.
4. **Search/pruning audit on quiet-move tactics (+5 to +15 Elo guess).** 111 of the 207 material losses start with a quiet or forcing non-capture within 2-6 plies, and a depth-13 search should see them. Test with LMR/futility/SEE-quiet pruning (`LMR_BASE`, `SEE_QUIET`, `QS_FUTILITY`, history pruning), singular and check extensions toggled over the tactical subset of the benchmark in (3). Example g179 (Rxe4, -650) where Sage still scores -105 at depth 24 suggests an eval or pruning problem, not just depth.
5. **Time management (+5 to +15 Elo guess).**
   - Spend more in the first 20 plies (taha 0.37 s vs Sage 0.26 s; 15% of Sage's decisive mistakes are here against 3% for taha).
   - Both engines end games with ~3.3 s unused. Sage uses less than its soft budget on stable positions; raise the soft fraction and moves-left horizon (`zengine.budget`: `moves_left = max(18, 40 - ply // 4)`) so about 80-90% of the clock is used.
   - Extend more when the search is unstable (score drops or best move changes); Sage's >= 0.5 s positions blunder 5.9% of the time. 4x time cut repeated blunders by about a quarter (37% -> 27%), so +30% time is worth maybe +5 Elo on its own.
6. **Draw handling: no change recommended.** 395/397 three-fold draws end at |eval| < 100 cp (SF d16); Sage chose none while ahead. 154 drawn games had Sage >= +1.5 for 3+ moves, but taha had the same in 136, so draw conversion is symmetric and not what separates the engines. The anti-repeat logic already exists. Failed conversions (108 endgame technique errors, 157 draws with a blown +1.5) are an eval/search problem and are covered by 1-4.

Book effect for context: Sage scores 0.55 when starting from the favourable side of the unbalanced book (start eval >= +50, n=750) vs taha's 0.81 on the same side; as the worse side Sage scores 0.19 vs taha's 0.45. Both converting and defending are weaker, by about 26 points each.

## 7. Caveats and uncertainty

- Stockfish depth 16 eval noise is about +/-20 cp. Mistake and drop numbers (decisive, loss) use depth 20. "Drop >= 100 into <= -100" is a threshold, not truth; with other thresholds the counts move. First-crossing alternative at depth 16: in 214/682 lost games the first crossing of -100 was a slow slide (< 50 cp loss in the crossing move), which my "decisive" definition mislabels as a later larger drop.
- Types are heuristics from SF's PVs: material swing in the first 6 plies versus SF's best line, forcing-move test, passed-pawn and king-zone proxies. King-safety and passed-pawn counts are probably under-counted because tactical labels take precedence. "Eval drift" is a residual class.
- Phase rule "queens off or <= 13 non-pawn points" makes many queenless middlegames count as endgame. Opening = first 20 plies of the PGN (after the book position), and the book exits at plies 12-14 of the full game.
- Sage re-runs use a cold hash table and no game history, so repetition and anti-repeat logic are not reproduced; results fluctuate between runs (time-based). The 0.25 s budget approximates but is not identical to what Sage used while 20+ games ran in parallel on the VM. The taha comparison used the same positions and clocks but not its game history either.
- Selection effects: positions where Sage blundered are picked on the outcome, so the "repeat rate" is biased downward (regression to the mean). The eval-error by Sage-score bucket is not shown for that reason.
- The v4 match was still running when I copied the PGN; only its first 303 games were analysed (the final 400-game match is -52 Elo). One v3 game (index 319, a Sage win/draw) hung Stockfish at depth 16 and is missing from all stats; all 682 losses are included.
- Clock values are reconstructed as 10 s + 0.1 s per move minus PGN move times (ignores overhead).
- Only 1 Stockfish version/depth class used; Stockfish's cp scale is not a ground truth for "winning chances" at |eval| > 500.
