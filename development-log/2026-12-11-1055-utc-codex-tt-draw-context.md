# Transposition-table draw contexts

- **Reproduced on Net 4.** A rule-50 TT hit carried a +534 cp score into
  a position that scored 0 cp with a cleared table. A separate ancestor
  bound survived a change of repetition history at the same halfmove clock.
- **Screened on Windows.** The packed clock tag kept the move and table
  size, passed the focused clock tests and took 2.36% less time at depth 11.
  Two history guards passed the targeted fixtures but cost 8.52% and 10.11%
  versus repetition plus the clock tag. All variants remain unpromoted.
  [Report, tests and raw evidence](https://github.com/NikodemSan/Sage/blob/28d5a9b7ed29a3d59d52cf3da3e21e373dd24ef9/research/experiments/codex/tt-draw-context/REPORT.md)
- **Next proposed screen.** Combine API history, legal en passant hashing
  and qsearch repetition through the public API. Keep the clock tag a
  separate comparison. Playing-strength evidence remains pending.
