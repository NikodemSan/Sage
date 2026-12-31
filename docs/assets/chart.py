"""Draw the strength figure in the README. Run: python3 docs/assets/chart.py

Each row is one match against the same opponent (the "v9" bot) at 10 s + 0.1 s
with UHO openings: Elo, lower and upper 95% bounds. Sources:
Sage 1, research/experiments/claude/REPORT.md (-264 +/- 76, 120 games);
Sage 2, the same record (-19 +/- 13, 1,400 games);
Sage 4 and 5, research/experiments/claude/sage5-20261230/README.md;
Sage 6, development-log/2026-12-31-1200-utc-claude-sage6-main.md.
"""
from pathlib import Path

OUT = Path(__file__).resolve().parent
# label, Elo, low, high, games, measured on the later setup
RESULTS = [("Sage 1", -264, -340, -188, "n = 120", False), ("Sage 2", -19, -32, -6, "n = 1400", False),
           ("Sage 4", 188, 167, 210, "n = 600", True), ("Sage 5", 212, 193, 234, "n = 600", True),
           ("Sage 6", 295, 274, 317, "n = 600", True)]
THEMES = {"light": ("#1f2328", "#59636e", "#d1d9e0", "#1a6e54", "#ffffff"),
          "dark": ("#e6edf3", "#9198a1", "#30363d", "#4cc29b", "#0d1117")}
TITLE = ("Elo against the v9 bot at 10 s + 0.1 s, with 95% ranges. Sage 1: -264 (preliminary). "
         "Sage 2: -19. Sage 4: +188. Sage 5: +212. Sage 6: +295.")


def draw(theme, width, height, suffix):
    ink, grey, grid, colour, page = THEMES[theme]
    left, right, top, bottom = 52, 10, 26, 46
    step = (width - left - right) / len(RESULTS)
    y = lambda v: top + (400 - v) / 800 * (height - top - bottom)

    def text(x, ty, value, fill=ink, anchor="middle", size=12, extra=""):
        return (f'<text x="{x:.1f}" y="{ty:.1f}" font-size="{size}" fill="{fill}" '
                f'text-anchor="{anchor}"{extra}>{value}</text>')

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" '
           f'height="{height}" role="img" font-family="Helvetica,Arial,sans-serif">',
           f"<title>{TITLE}</title>", text(4, 14, "Elo relative to v9", grey, "start")]
    for v in range(-400, 401, 200):
        dash = ' stroke-dasharray="4 3"' if v == 0 else ""
        out.append(f'<path d="M{left} {y(v):.1f}H{width - right}" stroke="{grey if v == 0 else grid}" '
                   f'stroke-width="1"{dash}/>')
        out.append(text(left - 8, y(v) + 4, f"{v:+d}".replace("-", "−") if v else "0", grey, "end"))
    out.append(f'<path d="M{left} {top}V{height - bottom}H{width - right}" stroke="{ink}" fill="none" stroke-width="1"/>')
    for i, (label, value, low, high, games, later) in enumerate(RESULTS):
        x = left + step * (i + 0.5)
        out.append(f'<path d="M{x:.1f} {y(high):.1f}V{y(low):.1f}M{x - 5:.1f} {y(high):.1f}h10'
                   f'M{x - 5:.1f} {y(low):.1f}h10" stroke="{colour}" stroke-width="1.2" fill="none"/>')
        out.append(f'<circle cx="{x:.1f}" cy="{y(value):.1f}" r="3.5" fill="{colour if later else page}" '
                   f'stroke="{colour}" stroke-width="1.5"/>')
        out.append(text(x + 8, y(value) + 4, f"{value:+d}".replace("-", "−"), ink, "start"))
        out.append(text(x, height - bottom + 17, label))
        out.append(text(x, height - bottom + 33, games, grey, size=11))
    (OUT / f"strength{suffix}-{theme}.svg").write_text("\n".join(out) + "\n</svg>\n", encoding="utf-8")


for theme in THEMES:
    draw(theme, 720, 340, "")
    draw(theme, 360, 300, "-narrow")
