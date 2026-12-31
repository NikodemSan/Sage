"""Draw the README pictures. Run: python3 docs/assets/make_art.py

Every number comes from the records named in README.md. Change a number here and
in the README's small print together. Big figures and the name are drawn as
paths, so they look the same on every system; small text uses system fonts.
"""
from pathlib import Path

OUT = Path(__file__).resolve().parent
INK, GREEN, GOLD = "#0F1A17", "#19C37D", "#FFC53D"
THEMES = {
    "dark": dict(bg=INK, card="#17251F", text="#F2F6F4", dim="#9DB1A8", line="#2A3D35",
                 green=GREEN, gold=GOLD, square="#19C37D", knight=GREEN, cut=INK),
    "light": dict(bg="#F5F2E9", card="#FFFFFF", text=INK, dim="#54645D", line="#DCD6C6",
                  green="#077A4B", gold="#8F6300", square="#0F1A17", knight=INK, cut="#F5F2E9"),
}
FONT = "'Helvetica Neue',Helvetica,Arial,'Liberation Sans',sans-serif"

# Block letters: centre lines in a box 56 wide (unless listed) and 100 high.
GLYPHS = {
    "0": "M16 0H40L56 16V84L40 100H16L0 84V16Z",
    "1": "M6 22L30 0V100",
    "2": "M0 18L16 0H40L56 16V36L0 100H56",
    "5": "M56 0H4L2 46H40L56 62V84L40 100H14L0 88",
    "6": "M52 0H22L0 28V84L16 100H40L56 84V64L40 48H0",
    "7": "M0 0H56L18 100",
    "9": "M4 100H34L56 72V16L40 0H16L0 16V36L16 52H56",
    "+": "M28 24V76M2 50H54",
    "×": "M4 28L48 74M48 28L4 74",
    ".": "M0 89H1",
    "S": "M56 14L42 0H16L0 16V34L16 50H40L56 66V84L40 100H14L0 86",
    "A": "M0 111V28L24 0H32L56 28V111M0 63H56",
    "G": "M56 16L40 0H16L0 16V84L16 100H40L56 84V54H28",
    "E": "M56 0H0V100H56M0 50H44",
}
WIDTHS = {"1": 30, ".": 1, "+": 56, "×": 52}


def word(text, x, y, h, colour, weight=23, anchor="start", gap=34):
    """Italic block lettering whose baseline is y and overall height is h."""
    s = h / (100 + weight)
    widths = [WIDTHS.get(c, 56) for c in text]
    total = (sum(widths) + gap * (len(text) - 1) + weight) * s + 0.18 * h
    x0 = x - {"start": 0, "middle": total / 2, "end": total}[anchor]
    out, at = [], weight / 2
    for c, w in zip(text, widths):
        out.append(f'<path transform="translate({at} 0)" d="{GLYPHS[c]}"/>')
        at += w + gap
    return (f'<g transform="translate({x0:.1f} {y - h:.1f}) scale({s:.4f}) translate(0 {100 + weight}) '
            f'skewX(-10) translate(0 {-100 - weight / 2})" fill="none" stroke="{colour}" '
            f'stroke-width="{weight}" stroke-linecap="square" stroke-linejoin="miter">{"".join(out)}</g>')


def text(x, y, value, size, colour, weight=500, anchor="start", italic=False, space=0):
    value = value.replace("&", "&amp;").replace("<", "&lt;")
    extra = ' font-style="italic"' if italic else ""
    extra += f' letter-spacing="{space}"' if space else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{colour}" '
            f'text-anchor="{anchor}"{extra}>{value}</text>')


def svg(name, theme, w, h, title, body, style=""):
    t = THEMES[theme]
    (OUT / f"{name}-{theme}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'role="img" font-family="{FONT}">\n<title>{title}</title>\n{style}'
        f'<rect width="{w}" height="{h}" rx="24" fill="{t["bg"]}"/>\n' + "\n".join(body) + "\n</svg>\n",
        encoding="utf-8")


KNIGHT = ("M118 372C122 318 160 290 190 256C208 236 222 220 218 200C196 222 168 222 142 232"
          "C122 240 120 266 92 268C66 268 44 250 50 226C62 196 100 150 122 118C132 100 148 86 162 80"
          "L162 22L200 66L222 26L238 80C310 98 352 164 352 250C352 302 334 344 326 372Z")


def knight(x, y, s, t):
    return (f'<g transform="translate({x} {y}) scale({s})">'
            f'<path d="{KNIGHT}" fill="{t["knight"]}"/>'
            f'<path d="M236 104C290 132 318 186 316 256C314 300 302 334 290 362" fill="none" '
            f'stroke="{t["cut"]}" stroke-width="10" stroke-dasharray="34 14"/>'
            f'<path d="M142 124L188 122C180 142 156 146 142 124Z" fill="{t["cut"]}"/>'
            f'<circle cx="80" cy="236" r="7" fill="{t["cut"]}"/>'
            f'<path d="M100 386H344V412H100ZM80 422H364V450H80Z" fill="{t["knight"]}"/></g>')


def board(x, y, cell, cols, rows, colour, opacity):
    cells = []
    for r in range(rows):
        for c in range(cols):
            if (r + c) % 2 == 0:
                fade = opacity * (0.25 + 0.75 * (c / (cols - 1))) * (0.35 + 0.65 * (r / (rows - 1)))
                cells.append(f'<rect x="{x + c * cell}" y="{y + r * cell}" width="{cell}" '
                             f'height="{cell}" fill="{colour}" opacity="{fade:.3f}"/>')
    return "".join(cells)


def jump(path, tip, t, width):
    """The knight's L-shaped move, drawn as a marching gold trail."""
    return (f'<path class="trail" d="{path}" fill="none" stroke="{t["gold"]}" stroke-width="{width}" '
            f'stroke-dasharray="{width * 2} {width}"/><path d="{tip}" fill="{t["gold"]}"/>')


def trail_style(width):
    return (f'<style>.trail{{animation:march 1.6s linear infinite}}@keyframes march{{to{{stroke-dashoffset:-{width * 3}}}}}'
            '@media (prefers-reduced-motion:reduce){.trail{animation:none}}</style>\n')


HERO_TITLE = ("Sage, a chess engine written in Python. Written in Python, plays like it isn't. "
              "+77 Elo over Sage 4, 450 games at 120 seconds plus 0.5 per move from near-level openings, "
              "95% interval 62 to 92.")


def hero():
    for theme, t in THEMES.items():
        body = [board(720, 0, 80, 6, 6, t["square"], 0.16),
                knight(770, 40, 0.98, t),
                jump("M768 452V150H812", "M810 134L838 150L810 166Z", t, 9),
                text(66, 76, "THE PYTHON CHESS ENGINE", 22, t["green"], 800, space=6),
                word("SAGE", 62, 266, 164, t["text"], 24, gap=38),
                text(64, 324, "Written in Python. Plays like it isn’t.", 34, t["text"], 800, italic=True),
                f'<path d="M66 352H690" stroke="{t["line"]}" stroke-width="2"/>',
                word("+77", 66, 466, 90, t["gold"], 22, gap=32),
                text(318, 401, "ELO OVER SAGE 4", 28, t["text"], 900, italic=True),
                text(318, 432, "450 games at 120 s + 0.5 s", 19, t["dim"]),
                text(318, 459, "near-level openings, 95%: +62 to +92", 19, t["dim"])]
        svg("hero", theme, 1200, 500, HERO_TITLE, body, trail_style(9))
        body = [board(100, 0, 80, 4, 5, t["square"], 0.17),
                text(30, 48, "THE PYTHON CHESS ENGINE", 15, t["green"], 800, space=4),
                word("SAGE", 28, 180, 106, t["text"], 24, gap=36),
                knight(90, 188, 0.6, t),
                jump("M52 418V250H104", "M102 238L124 250L102 262Z", t, 7),
                text(210, 504, "Written in Python.", 30, t["text"], 800, "middle", True),
                text(210, 540, "Plays like it isn’t.", 30, t["text"], 800, "middle", True),
                f'<path d="M30 564H390" stroke="{t["line"]}" stroke-width="2"/>',
                word("+77", 210, 660, 80, t["gold"], 22, "middle", 32),
                text(210, 696, "ELO OVER SAGE 4", 24, t["text"], 900, "middle", True),
                text(210, 725, "450 games at 120 s + 0.5 s", 16, t["dim"], anchor="middle"),
                text(210, 748, "near-level openings, 95%: +62 to +92", 16, t["dim"], anchor="middle")]
        svg("hero-phone", theme, 420, 772, HERO_TITLE, body, trail_style(7))


TILES = [
    ("+77", "ELO OVER SAGE 4", ["450 games, 120 s + 0.5 s", "near-level openings", "95%: +62 to +92"]),
    ("+295", "ELO OVER A RIVAL", ["joint 2nd’s contest bot", "600 games, 10 s + 0.1 s", "unbalanced, +274 to +317"]),
    ("2.6×", "THE POSITIONS", ["per second, against that", "same rival, measured in", "the same 600 games"]),
    ("2", "LOSSES IN 450", ["against Sage 4", "100 wins, 348 draws", "120 s + 0.5 s"]),
]


def stats():
    title = ("Four figures. +77 Elo over Sage 4 (450 games, 120 s + 0.5 s, near-level openings, 95% +62 to +92). "
             "+295 Elo over the joint 2nd team's contest bot (600 games, 10 s + 0.1 s, unbalanced openings, "
             "+274 to +317). About 2.6 times that bot's positions per second in those games. "
             "2 losses in 450 games against Sage 4, with 100 wins and 348 draws.")
    for theme, t in THEMES.items():
        for name, cols, w, h, tw, th in [("stats", 4, 1200, 310, 279, 278), ("stats-phone", 2, 420, 520, 195, 248)]:
            body = []
            for i, (big, label, small) in enumerate(TILES):
                wide = cols == 4
                gx = 16 if wide else 10
                x = gx + (i % cols) * (tw + (w - 2 * gx - cols * tw) / (cols - 1))
                y = gx + (i // cols) * (th + (8 if not wide else 0))
                colour = t["gold"] if i % 2 == 0 else t["green"]
                body.append(f'<rect x="{x:.1f}" y="{y}" width="{tw}" height="{th}" rx="16" fill="{t["card"]}"/>'
                            f'<rect x="{x + 20:.1f}" y="{y}" width="56" height="7" fill="{colour}"/>')
                body.append(word(big, x + tw / 2 - 3, y + (130 if wide else 108), 86 if wide else 62,
                                 colour, 22, "middle", 30))
                body.append(text(x + tw / 2, y + (174 if wide else 144), label, 23 if wide else 17,
                                 t["text"], 900, "middle", True))
                for n, line in enumerate(small):
                    body.append(text(x + tw / 2, y + (207 if wide else 173) + n * (24 if wide else 21), line,
                                     18 if wide else 14, t["dim"], anchor="middle"))
            svg(name, theme, w, h, title, body)


# name, Elo against the v9 bot, low, high, games
CLIMB = [("Sage 1", -264, -340, -188, "120 games*"), ("Sage 2", -19, -32, -6, "1,400 games"),
         ("Sage 4", 188, 167, 210, "600 games"), ("Sage 5", 212, 193, 234, "600 games"),
         ("Sage 6", 295, 274, 317, "600 games")]


def climb():
    title = ("Strength climb: Elo against the same rival, the v9 bot of the team that finished joint 2nd, "
             "at 10 s + 0.1 s. Sage 1: -264 (120 games, preliminary). Sage 2: -19. Sage 4: +188. "
             "Sage 5: +212. Sage 6: +295. Machines differ between versions.")
    for theme, t in THEMES.items():
        for name, w, h, left, right, top, bottom, phone in [
                ("climb", 1200, 640, 90, 40, 130, 110, False), ("climb-phone", 420, 580, 48, 8, 118, 112, True)]:
            step = (w - left - right) / len(CLIMB)
            X = lambda i: left + step * (i + 0.5)
            Y = lambda v: top + (360 - v) / 750 * (h - top - bottom)
            small = 13 if phone else 18
            body = [text(24 if phone else 44, 46 if phone else 62, "THE CLIMB", 30 if phone else 42,
                         t["text"], 900, italic=True),
                    text(24 if phone else 44, 72 if phone else 96,
                         "Elo against one rival: joint 2nd’s contest bot" if phone else
                         "Elo against one rival: the contest bot of the team that finished joint 2nd",
                         14 if phone else 21, t["dim"])]
            if phone:
                body.append(text(24, 92, "Fast games: 10 s + 0.1 s a side", 14, t["dim"]))
            for v in (-300, -150, 150, 300):
                body.append(f'<path d="M{left} {Y(v):.1f}H{w - right}" stroke="{t["line"]}"/>')
                body.append(text(left - 8, Y(v) + 5, f"{v:+d}", small, t["dim"], anchor="end"))
            body.append(f'<path d="M{left} {Y(0):.1f}H{w - right}" stroke="{t["gold"]}" stroke-width="3"/>')
            body.append(text(left - 8, Y(0) + 5, "0", small, t["gold"], 800, "end"))
            body.append(text(w - right - 4, Y(0) + (20 if phone else 26), "LEVEL WITH THE RIVAL",
                             12 if phone else 18, t["gold"], 800, "end", space=1))
            for i in range(len(CLIMB) - 1):
                dash = ' stroke-dasharray="4 8"' if i < 2 else ""
                body.append(f'<path d="M{X(i):.1f} {Y(CLIMB[i][1]):.1f}L{X(i + 1):.1f} {Y(CLIMB[i + 1][1]):.1f}" '
                            f'stroke="{t["green"]}" stroke-width="{4 if phone else 6}"{dash}/>')
            for i, (label, v, lo, hi, games) in enumerate(CLIMB):
                x, y, last = X(i), Y(v), i == len(CLIMB) - 1
                cap = 6 if phone else 10
                body.append(f'<path d="M{x:.1f} {Y(hi):.1f}V{Y(lo):.1f}M{x - cap:.1f} {Y(hi):.1f}h{2 * cap}'
                            f'M{x - cap:.1f} {Y(lo):.1f}h{2 * cap}" stroke="{t["text"]}" stroke-width="2" fill="none"/>')
                r = (9 if last else 6) if phone else (15 if last else 10)
                body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{t["gold"] if last else (t["bg"] if i < 2 else t["green"])}" '
                            f'stroke="{t["gold"] if last else t["green"]}" stroke-width="{3 if phone else 5}"/>')
                figure = f"{v:+d}".replace("-", "−")
                size = (20 if last else 15) if phone else (44 if last else 28)
                fx, fy, anchor = x, Y(hi) - (10 if phone else 18), "middle"
                if i == 0:
                    fx, fy, anchor = x + (10 if phone else 22), y + (5 if phone else 10), "start"
                if phone and last:
                    fx, anchor = w - right - 2, "end"
                body.append(text(f"{fx:.1f}", f"{fy:.1f}", figure, size, t["gold"] if last else t["text"], 900, anchor, True))
                base = h - bottom + (30 if phone else 38)
                body.append(text(f"{x:.1f}", base, label, 15 if phone else 24, t["text"], 800, "middle"))
                body.append(text(f"{x:.1f}", base + (19 if phone else 27), games.replace(" games", "") if phone else games,
                                 small, t["dim"], anchor="middle"))
            notes = (["Bottom row: games played. *Preliminary.", "Machines differ, so read gaps loosely."]
                     if phone else
                     ["All at 10 s + 0.1 s. Bars are 95% ranges. *Preliminary. Machines differ between versions, so read gaps loosely."])
            for n, line in enumerate(notes):
                body.append(text(w / 2, h - (36 if phone else 20) + n * 19, line, 13 if phone else 17,
                                 t["dim"], anchor="middle"))
            svg(name, theme, w, h, title, body)


def mini_board(t, x, y, c, lit=()):
    out = [f'<rect x="{x}" y="{y}" width="{8 * c}" height="{8 * c}" fill="{t["bg"]}"/>']
    for r in range(8):
        for f in range(8):
            if (r + f) % 2:
                out.append(f'<rect x="{x + f * c}" y="{y + r * c}" width="{c}" height="{c}" fill="{t["green"]}" opacity=".3"/>')
    for f, r, colour in lit:
        out.append(f'<rect x="{x + f * c}" y="{y + r * c}" width="{c}" height="{c}" fill="{t["gold"]}" opacity="{colour}"/>')
    return "".join(out)


def pawns(t, x, y, c, squares):
    return "".join(f'<circle cx="{x + (f + .5) * c}" cy="{y + (r + .5) * c}" r="{c * .3}" fill="{t["text"]}"/>'
                   for f, r in squares)


def picture(t, kind):
    """One 260 x 180 drawing."""
    home = [(f, r) for r in (0, 1, 6, 7) for f in range(8)]
    if kind == 0:
        return (mini_board(t, 6, 8, 20) + pawns(t, 6, 8, 20, home) +
                f'<circle cx="214" cy="88" r="38" fill="none" stroke="{t["gold"]}" stroke-width="7"/>'
                f'<path d="M214 64V88L232 100M202 40h24" fill="none" stroke="{t["gold"]}" stroke-width="7"/>' +
                text(214, 156, "2:00", 24, t["text"], 900, "middle", True))
    if kind == 1:
        lines, dots = [], []
        for i, a in enumerate((50, 130, 210)):
            best = i == 1
            lines.append(f'<path d="M130 20L{a} 88" stroke="{t["gold"] if best else t["line"]}" stroke-width="{6 if best else 3}"/>')
            for j, b in enumerate((a - 26, a, a + 26)):
                hot = best and j == 2
                lines.append(f'<path d="M{a} 88L{b} 156" stroke="{t["gold"] if hot else t["line"]}" stroke-width="{6 if hot else 3}"/>')
                dots.append(f'<circle cx="{b}" cy="156" r="9" fill="{t["gold"] if hot else t["dim"]}"/>')
            dots.append(f'<circle cx="{a}" cy="88" r="13" fill="{t["gold"] if best else t["green"]}"/>')
        return "".join(lines) + f'<circle cx="130" cy="20" r="17" fill="{t["green"]}"/>' + "".join(dots)
    if kind == 2:
        cols = [(40, (26, 62, 98, 134, 170)), (134, (50, 98, 146)), (222, (98,))]
        out = [f'<path d="M{xa} {ya}L{xb} {yb}" stroke="{t["green"]}" stroke-width="2" opacity=".45"/>'
               for (xa, a), (xb, b) in zip(cols, cols[1:]) for ya in a for yb in b]
        for n, (x, ys) in enumerate(cols):
            out += [f'<circle cx="{x}" cy="{y}" r="{24 if n == 2 else 12}" fill="{t["gold"] if n == 2 else t["green"]}"/>' for y in ys]
        return "".join(out) + text(222, 106, "+/−", 22, INK if t["bg"] == INK else "#FFFFFF", 900, "middle")
    pieces = [p for p in home if p != (1, 0)]
    return (mini_board(t, 50, 8, 20, ((1, 0, .45), (2, 2, .8))) + pawns(t, 50, 8, 20, pieces + [(2, 2)]) +
            f'<path d="M80 18V58H90" fill="none" stroke="{t["gold"]}" stroke-width="5"/><path d="M88 49L101 58L88 67Z" fill="{t["gold"]}"/>')


STEPS = [("LOOK", "A position and a clock", "go in."),
         ("SEARCH", "It tries moves, replies,", "and replies to those."),
         ("JUDGE", "A neural network scores", "where each line ends."),
         ("MOVE", "One move comes out:", "here, the knight to c6.")]


def think():
    title = ("How Sage thinks in four pictures. 1 Look: a position and a clock go in. 2 Search: it tries moves, "
             "replies, and replies to those. 3 Judge: a neural network scores where each line ends. "
             "4 Move: one move comes out, here the knight to c6.")
    for theme, t in THEMES.items():
        for name, cols, w, h, tw, th, s in [("think", 4, 1200, 372, 280, 340, 1.0), ("think-phone", 2, 420, 508, 196, 240, 0.7)]:
            body, g = [], (w - cols * tw) / (cols + 1)
            for i, (head, a, b) in enumerate(STEPS):
                x, y = g + (i % cols) * (tw + g), g + (i // cols) * (th + g)
                body.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{tw}" height="{th}" rx="16" fill="{t["card"]}"/>')
                body.append(f'<g transform="translate({x + (tw - 260 * s) / 2:.1f} {y + 16}) scale({s})">{picture(t, i)}</g>')
                wide = cols == 4
                ty = y + (246 if wide else 172)
                body.append(text(x + 14, ty, f"{i + 1}  {head}", 28 if wide else 20, t["green"], 900, italic=True))
                for n, line in enumerate((a, b)):
                    body.append(text(x + 14, ty + (34 if wide else 25) + n * (27 if wide else 20), line,
                                     20 if wide else 14, t["text"]))
            svg(name, theme, w, h, title, body)


if __name__ == "__main__":
    hero()
    stats()
    climb()
    think()
