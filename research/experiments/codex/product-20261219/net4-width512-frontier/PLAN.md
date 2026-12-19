2026-12-17 | Codex | Conventional 512 search frontier
Question: how much does improving absolute evaluation help choose between sibling moves?
Replay all 48 archived K8 d15 roots (pin 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38, conventional 512).
Require identical move, score, node total and iterations excluding wall time. Capture direct
negamax -> qsearch entries, no TT hit or check, no pseudo-promotion or SEE >=0 capture,
legal paths without nulls, at most 32 plies. Sample up to 16 distinct parents per root
before labeling, 2 distinct children from same call, fixed seed 171226 + root. Include
the 48 game roots for a descriptive control. No model disagreement selection.
Fresh SF18, one thread, 32 MiB, 30k nodes per FEN, child side to move. Primary
set both |scores| <=300 cp. Compare mean regret in cp (absolute SF gap if wrong,
half on ties), error on score differences, individual absolute error. Paired cluster
bootstrap over roots. Compare Net4, epoch4, 812M 256, conventional 512, Joint512,
11-region 512, and actual corrected stand pat. Check label sensitivity on same pairs
at 120k and all pairs clipped +/-300. Secondary: shared errors and threshold crossings.
Diagnostic only. No Elo inference. No gradient updates, no promotion.
