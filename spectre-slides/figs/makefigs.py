# -*- coding: utf-8 -*-
"""Generate the Spectre-deck figures as standalone SVG.

Seven figures:

  fig-contract.svg     architectural vs microarchitectural state, and what a
                       squash does to each
  fig-layout.svg       the victim's memory, the out-of-bounds byte, and the
                       256-page probe array
  fig-flushreload.svg  the Flush+Reload decoder as a timeline
  fig-onepage.svg      the four stages of the attack on one page
  fig-meltdown.svg     the permission-check race, Intel vs AMD
  fig-taxonomy.svg     the Canella grid: how the window opens x what leaks
  fig-timeline.svg     January 2018 to 2025

Run:  python3 makefigs.py
"""
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)))

INK   = "#1a4f8b"
DARK  = "#12365f"
LIGHT = "#e8eef7"
MID   = "#7ea2c8"
ACCENT = "#c2410c"
GREEN = "#15803d"
RED   = "#b91c1c"
GRAY  = "#6b7280"
WARM  = "#fbeee9"
COOL  = "#eef4fb"
FONT  = "Lato, 'Helvetica Neue', Helvetica, Arial, sans-serif"


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def T(x, y, s, size=15, anchor="start", fill=DARK, bold=False, italic=False, op=1.0):
    st = 'font-family="%s" font-size="%d" fill="%s"' % (FONT, size, fill)
    if op != 1.0:
        st += ' opacity="%.2f"' % op
    if bold:
        st += ' font-weight="700"'
    if italic:
        st += ' font-style="italic"'
    return '<text x="%.1f" y="%.1f" text-anchor="%s" %s>%s</text>' % (
        x, y, anchor, st, esc(s))


def L(x1, y1, x2, y2, stroke=INK, w=2, dash=None, op=1.0, arrow=False):
    d = ' stroke-dasharray="%s"' % dash if dash else ""
    a = ' marker-end="url(#a%s)"' % stroke[1:] if arrow else ""
    return ('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" '
            'stroke-width="%.1f" stroke-linecap="round"%s%s opacity="%.2f"/>'
            % (x1, y1, x2, y2, stroke, w, d, a, op))


def R(x, y, w, h, fill="none", stroke=INK, sw=2, rx=0, dash=None, op=1.0):
    d = ' stroke-dasharray="%s"' % dash if dash else ""
    return ('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%d" '
            'fill="%s" stroke="%s" stroke-width="%.1f"%s opacity="%.2f"/>'
            % (x, y, w, h, rx, fill, stroke, sw, d, op))


def C(cx, cy, r, fill=INK, stroke="none", sw=0):
    return ('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s" stroke="%s" '
            'stroke-width="%.1f"/>' % (cx, cy, r, fill, stroke, sw))


def wrap(w, h, body, title=None):
    defs = ['<defs>']
    for col in (INK, ACCENT, RED, GREEN, GRAY, DARK, MID):
        defs.append(
            '<marker id="a%s" viewBox="0 0 10 10" refX="9" refY="5" '
            'markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
            '<path d="M 0 0 L 10 5 L 0 10 z" fill="%s"/></marker>'
            % (col[1:], col))
    defs.append('</defs>')
    t = ""
    if title:
        t = T(w / 2, 38, title, 20, "middle", INK, bold=True)
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
            'viewBox="0 0 %d %d">\n%s\n%s\n%s\n</svg>\n'
            % (w, h, w, h, "\n".join(defs), t, body))


# --------------------------------------------------------------- fig-contract
def fig_contract():
    w, h = 900, 450
    b = []
    b.append(R(30, 70, 400, 292, COOL, INK, 2, 10))
    b.append(T(50, 106, "Architectural state", 19, fill=INK, bold=True))
    b.append(T(50, 130, "what the ISA promises you", 13, fill=GRAY, italic=True))
    for i, s in enumerate(["registers", "memory", "the program counter"]):
        y = 175 + i * 34
        b.append(C(60, y - 5, 4, INK))
        b.append(T(76, y, s, 15))
    b.append(L(230, 296, 230, 330, GREEN, 2, arrow=True))
    b.append(T(230, 350, "squash \u2192 restored exactly", 15, "middle", GREEN, bold=True))

    b.append(R(470, 70, 400, 292, WARM, ACCENT, 2, 10))
    b.append(T(490, 106, "Microarchitectural state", 19, fill=ACCENT, bold=True))
    b.append(T(490, 130, "what the hardware actually does", 13, fill=GRAY, italic=True))
    for i, s in enumerate(["L1 / L2 / L3 caches", "TLB entries",
                           "branch predictors", "fill and store buffers"]):
        y = 168 + i * 30
        b.append(C(500, y - 5, 4, ACCENT))
        b.append(T(516, y, s, 15))
    b.append(L(670, 296, 670, 330, RED, 2, arrow=True))
    b.append(T(670, 350, "squash \u2192 unchanged", 15, "middle", RED, bold=True))

    b.append(T(450, 412, "The gap between these two panels is the entire bug class.",
               17, "middle", DARK, bold=True))
    return wrap(w, h, "\n".join(b))


# ----------------------------------------------------------------- fig-layout
def fig_layout():
    w, h = 940, 420
    b = []
    b.append(T(40, 78, "the victim's memory", 15, fill=GRAY, bold=True))

    # array1_size
    b.append(R(40, 92, 110, 52, "#ffffff", INK, 1.6, 4))
    b.append(T(95, 114, "array1_size", 12, "middle", INK, bold=True))
    b.append(T(95, 132, "= 16", 13, "middle", GRAY))

    # array1, 16 bytes
    b.append(R(160, 92, 240, 52, LIGHT, INK, 1.6, 4))
    for i in range(1, 16):
        b.append(L(160 + i * 15, 92, 160 + i * 15, 144, MID, 1, op=0.7))
    b.append(T(280, 114, "array1[0 .. 15]", 12, "middle", INK, bold=True))
    b.append(T(280, 132, "in bounds", 12, "middle", GREEN))

    # the secret, immediately after
    b.append(R(400, 92, 230, 52, WARM, ACCENT, 1.8, 4, dash="6 4"))
    b.append(T(515, 114, "the secret", 12, "middle", ACCENT, bold=True))
    b.append(T(515, 132, "x \u2265 16 reads here", 12, "middle", ACCENT))

    # the out-of-bounds index
    b.append(L(392, 118, 412, 118, ACCENT, 2, arrow=True))
    b.append(T(402, 168, "array1[x]", 13, "middle", ACCENT, bold=True, italic=True))
    b.append(T(402, 186, "x \u2265 16", 12, "middle", GRAY))

    # probe array: 256 pages
    x0, y0, bw, bh, gap = 40, 240, 3.0, 62, 0.35
    for i in range(256):
        x = x0 + i * (bw + gap)
        if i == 84:
            b.append(R(x, y0, bw, bh, ACCENT, ACCENT, 0))
        else:
            b.append(R(x, y0, bw, bh, MID, MID, 0, op=0.45))
    hx = x0 + 84 * (bw + gap) + bw / 2
    b.append(T(40, y0 + bh + 20, "page 0", 11, fill=GRAY))
    b.append(T(hx, y0 + bh + 20, "page 84", 12, "middle", ACCENT, bold=True))
    b.append(T(900, y0 + bh + 20, "page 255", 11, "end", fill=GRAY))

    # secret -> page
    b.append(L(515, 148, hx, y0 - 8, ACCENT, 2, dash="5 4", arrow=True))
    b.append(T(690, 208, "probe[secret \u00d7 4096]", 14, "middle", ACCENT, bold=True))

    b.append(T(470, 362,
               "the probe array \u2014 256 pages \u00d7 4096 B, one page per byte value",
               14, "middle", GRAY, bold=True))
    b.append(T(470, 392,
               "4096 is the page size: every byte value lands on its own page, "
               "and its own cache line.",
               15, "middle", DARK, bold=True))
    return wrap(w, h, "\n".join(b))


# ------------------------------------------------------------ fig-flushreload
def fig_flushreload():
    w, h = 940, 420
    b = []
    x0, x1 = 130, 900
    span = x1 - x0

    def X(f):
        return x0 + f * span

    lanes = [
        ("attacker", "flush", INK, [
            (0.00, 0.24, "clflush all 256 probe pages", LIGHT, INK),
        ]),
        ("victim", "train", GREEN, [
            (0.26, 0.50, "30 \u00d7 victim(0)", "#e6f4ea", GREEN),
            (0.52, 0.68, "victim(16)", WARM, ACCENT),
        ]),
        ("attacker", "reload", INK, [
            (0.70, 1.00, "time all 256 pages with rdtscp", LIGHT, INK),
        ]),
    ]

    for i, (who, what, col, bars) in enumerate(lanes):
        y = 90 + i * 70
        b.append(T(x0 - 14, y + 15, who, 13, "end", GRAY, bold=True))
        b.append(T(x0 - 14, y + 32, what, 12, "end", col, italic=True))
        for (a, bb, label, fill, stroke) in bars:
            xa, xb = X(a), X(bb)
            b.append(R(xa, y, xb - xa, 34, fill, stroke, 1.6, 4))
            b.append(T((xa + xb) / 2, y + 22, label, 12, "middle", DARK))

    # the leak
    ly = 300
    b.append(T(x0 - 14, ly + 22, "the leak", 13, "end", ACCENT, bold=True))
    b.append(R(X(0.70), ly, 16, 34, ACCENT, ACCENT, 0, 3))
    b.append(T(X(0.70) + 28, ly + 22,
               "one page is fast.  that index is the byte.", 13, fill=ACCENT, bold=True))

    b.append(L(x0, 58, x1, 58, GRAY, 1.4, op=0.5))
    b.append(T(x1, 50, "time \u2192", 12, "end", GRAY))

    b.append(T(470, 376,
               "One measurement per candidate: ~60 cycles is a hit, ~250 is a miss.",
               15, "middle", DARK, bold=True))
    b.append(T(470, 400,
               "256 timings, one outlier.  That is the whole decoder.",
               14, "middle", GRAY, italic=True))
    return wrap(w, h, "\n".join(b))


# ---------------------------------------------------------------- fig-onepage
def fig_onepage():
    w, h = 940, 330
    b = []
    stages = [
        ("STEER", INK, "mistrain a branch,\nor poison a predictor"),
        ("EXECUTE", GREEN, "the wrong path runs\nthe victim's own code"),
        ("ENCODE", ACCENT, "the secret picks\none cache line"),
        ("DECODE", RED, "time the lines,\nread the byte"),
    ]
    bw, bh, gap = 196, 118, 30
    x = 30
    for i, (name, col, sub) in enumerate(stages):
        b.append(R(x, 90, bw, bh, "#ffffff", col, 2, 8))
        b.append(R(x, 90, bw, 30, col, col, 0, 8))
        b.append(T(x + bw / 2, 111, name, 14, "middle", "#ffffff", bold=True))
        for j, ln in enumerate(sub.split("\n")):
            b.append(T(x + bw / 2, 152 + j * 20, ln, 12.5, "middle", DARK))
        if i < 3:
            b.append(L(x + bw + 5, 149, x + bw + gap - 5, 149, GRAY, 2, arrow=True))
        x += bw + gap

    b.append(T(470, 60, "Four stages, and not one of them is a memory-safety bug.",
               16, "middle", INK, bold=True))
    b.append(T(470, 286,
               "Every step is a performance feature doing exactly what it was built to do.",
               15, "middle", DARK, bold=True))
    return wrap(w, h, "\n".join(b))


# --------------------------------------------------------------- fig-meltdown
def fig_meltdown():
    w, h = 940, 430
    b = []

    # Intel
    b.append(T(40, 70, "Intel: the check resolves after the load issues",
               15, fill=INK, bold=True))
    b.append(R(40, 88, 190, 44, LIGHT, INK, 1.6, 4))
    b.append(T(135, 115, "load issues", 13, "middle", DARK, bold=True))
    b.append(R(250, 88, 190, 44, LIGHT, INK, 1.6, 4))
    b.append(T(345, 115, "permission check", 13, "middle", DARK))
    b.append(R(460, 88, 150, 44, "#fdeaea", RED, 1.8, 4))
    b.append(T(535, 115, "fault", 13, "middle", RED, bold=True))
    b.append(L(232, 110, 246, 110, GRAY, 2, arrow=True))
    b.append(L(442, 110, 456, 110, GRAY, 2, arrow=True))

    b.append(L(135, 136, 135, 176, RED, 2, arrow=True))
    b.append(T(150, 162, "the data is already in the pipeline", 13, fill=RED, bold=True))
    b.append(R(40, 180, 570, 40, WARM, ACCENT, 1.6, 4, dash="6 4"))
    b.append(T(325, 205,
               "a dependent instruction encodes it into the cache  \u2014  and survives",
               12.5, "middle", ACCENT, bold=True))

    # AMD
    b.append(T(40, 268, "AMD: the check gates the issue",
               15, fill=INK, bold=True))
    b.append(R(40, 286, 190, 44, LIGHT, INK, 1.6, 4))
    b.append(T(135, 313, "permission check", 13, "middle", DARK, bold=True))
    b.append(R(250, 286, 190, 44, LIGHT, INK, 1.6, 4))
    b.append(T(345, 313, "load issues", 13, "middle", DARK))
    b.append(R(460, 286, 150, 44, "#fdeaea", RED, 1.8, 4))
    b.append(T(535, 313, "fault", 13, "middle", RED, bold=True))
    b.append(L(232, 308, 246, 308, GRAY, 2, arrow=True))
    b.append(L(442, 308, 456, 308, GRAY, 2, arrow=True))
    b.append(T(640, 313, "nothing to leak", 13, fill=GREEN, bold=True))

    b.append(T(470, 396,
               "The check moved.  The speculation did not.", 16, "middle", DARK, bold=True))
    return wrap(w, h, "\n".join(b))


# --------------------------------------------------------------- fig-taxonomy
def fig_taxonomy():
    w, h = 940, 500
    b = []
    gx, gy, cw, ch = 210, 130, 340, 150

    b.append(T(gx + cw / 2, 96, "leaks through the cache or TLB", 14, "middle", INK, bold=True))
    b.append(T(gx + cw + 20 + cw / 2, 96, "leaks through an internal buffer",
               14, "middle", INK, bold=True))

    rows = ["the window opens\nby a FAULT", "the window opens\nby a MISPREDICTION"]
    for i, r in enumerate(rows):
        for j, ln in enumerate(r.split("\n")):
            b.append(T(gx - 20, gy + i * ch + 66 + j * 18, ln, 13, "end",
                       ACCENT if i == 0 else GREEN, bold=True))

    cells = [
        (0, 0, ["Meltdown", "L1TF / Foreshadow"], WARM, ACCENT),
        (0, 1, ["MDS / RIDL / ZombieLoad", "TAA", "CacheOut", "SRBDS / CrossTalk"],
         WARM, ACCENT),
        (1, 0, ["Spectre v1  \u00b7  v2  \u00b7  v4", "SpectreRSB / Retbleed",
                "BHI  \u00b7  Inception  \u00b7  SLAM"], COOL, GREEN),
        (1, 1, ["LVI", "Downfall"], COOL, GREEN),
    ]
    for (i, j, items, fill, stroke) in cells:
        x, y = gx + j * (cw + 20), gy + i * ch
        b.append(R(x, y, cw, ch - 20, fill, stroke, 1.8, 6))
        for k, it in enumerate(items):
            b.append(T(x + cw / 2, y + 38 + k * 26, it, 13, "middle", DARK))

    b.append(T(470, 452,
               "Both axes are performance features: faults for precise exceptions, "
               "mispredictions for speed.",
               14, "middle", DARK, bold=True))
    b.append(T(470, 476,
               "Remove either one and you remove the bug \u2014 and the performance.",
               13, "middle", GRAY, italic=True))
    return wrap(w, h, "\n".join(b))


# --------------------------------------------------------------- fig-timeline
def fig_timeline():
    w, h = 940, 430
    b = []

    years = [
        ("2017", ["reported", "in June"], False),
        ("2018", ["Spectre", "Meltdown", "v4 / SSB", "v3a", "L1TF", "NetSpectre"], True),
        ("2019", ["MDS \u00d74", "SWAPGS", "TAA"], False),
        ("2020", ["LVI", "CrossTalk", "CacheOut"], False),
        ("2021", ["\u2014"], False),
        ("2022", ["BHI", "Retbleed", "EntryBleed"], False),
        ("2023", ["Downfall", "Inception", "Zenbleed"], False),
        ("2024", ["SLAM", "Ghostwrite"], False),
        ("2025", ["still", "arriving"], False),
    ]

    x0, x1 = 40, 900
    n = len(years)
    colw = (x1 - x0) / n
    base = 356.0
    unit = 24.0

    b.append(T(470, 40, "Nine years of the same bug class", 20, "middle", INK, bold=True))

    for i, (yr, items, hi) in enumerate(years):
        cx = x0 + colw * (i + 0.5)
        bw = colw - 16
        cnt = len(items)
        top = base - cnt * unit
        fill = WARM if hi else COOL
        stroke = ACCENT if hi else MID
        b.append(R(cx - bw / 2, top, bw, base - top, fill, stroke, 1.6, 4))
        for k, it in enumerate(items):
            yy = base - (cnt - k) * unit + 16
            b.append(T(cx, yy, it, 10.5, "middle", DARK))
        b.append(T(cx, base + 22, yr, 13, "middle", DARK, bold=True))

    b.append(L(x0, base, x1, base, INK, 2))

    b.append(T(470, 408,
               "Not a monotone climb \u2014 but never a year without a new one.",
               14, "middle", GRAY, italic=True))
    return wrap(w, h, "\n".join(b))


def main():
    figs = {
        "fig-contract.svg": fig_contract,
        "fig-layout.svg": fig_layout,
        "fig-flushreload.svg": fig_flushreload,
        "fig-onepage.svg": fig_onepage,
        "fig-meltdown.svg": fig_meltdown,
        "fig-taxonomy.svg": fig_taxonomy,
        "fig-timeline.svg": fig_timeline,
    }
    for name, fn in figs.items():
        path = os.path.join(OUT, name)
        with open(path, "w") as f:
            f.write(fn())
        print("wrote", name, os.path.getsize(path), "bytes")


if __name__ == "__main__":
    main()
