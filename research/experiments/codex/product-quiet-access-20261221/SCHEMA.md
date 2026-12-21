# Saved alternatives

One compressed numpy file per root. Read array x with allow_pickle=False. Each row has 40 signed 64-bit columns. A group is the root slot and column 39, independent of depth, key or ply collisions. Group order is ordinary priority among legal non-hash quiets. The numerical move format and piece codes are in zboard.py on the pinned main commit. A score strictly above column 7 passes the parent's null window.

| Index | Meaning |
|---|---|
| 0-3 | Parent key, node count before quiet stage, ply, depth |
| 4-7 | Side, already searched legal moves, static estimate after TT adjustment, alpha |
| 8-10 | Improving, cut node, total pieces |
| 11-13 | TT move, previous and two-ply previous piece times 120 plus destination, -1 for missing previous context |
| 14-17 | Board packed into four words, a1 first, 4 bits per square, low nibble first |
| 18 | Castling rights bits |
| 19-22 | Move, piece, zero-based order among all pseudo-legal options, original ordering score |
| 23-25 | Main history and two continuation histories at the onset of the quiet stage. The stored score was assigned before earlier siblings were searched. |
| 26 | Gives check |
| 27-30 | Parent value and nodes at d-1, then at d. Negative node count means capped. |
| 31 | 0 never reached, 1 reached but pruned, 2 searched, 3 interrupted during search |
| 32-34 | Ordinary search value, cost with any retries, initial reduction if searched |
| 35-36 | Ordinary best at exit, completed group flag |
| 37-39 | TT depth, en passant mailbox square, menu number within root |

Unfilled live fields are zero. Exclude incomplete groups and capped probes from the primary assessment. Zero nodes on an uncapped query can indicate a valid immediate draw. Empty menus may occur if every quiet is illegal. Only their counts are retained.
