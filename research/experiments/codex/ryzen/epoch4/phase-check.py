"""Codex, 2026-12-15. Run python -B phase-check.py on the published epoch-four data.

Exploratory MAE in cp on 837 selected quiet positions, using the stored
Stockfish 18 30k-node reference. A post-hoc multiplier on the final score
does not simulate retraining or measure playing strength.
"""
import json
from pathlib import Path
from statistics import mean

training = Path(__file__).resolve().parent / "training"
rows = json.loads((training / "test.json").read_text(encoding="utf-8"))
scores = json.loads((training / "assessment/static.json").read_text(encoding="utf-8"))
print("pieces network n MAE MAE_at_85_percent")
for low, high in ((7, 8), (9, 20), (21, 32)):
    for net in ("weights.npz", "epoch-4.npz"):
        values = scores["per_row"][net]
        assert len(values) == len(rows) == 837
        pairs = [
            (score, row["cp"])
            for score, row in zip(values, rows)
            if low <= sum(c.isalpha() for c in row["fen"].split()[0]) <= high
        ]
        errors = [mean(abs(k * x - y) for x, y in pairs) for k in (1, 0.85)]
        print(f"{low}-{high}", net, len(pairs), *(round(e, 2) for e in errors))
