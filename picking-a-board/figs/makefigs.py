# -*- coding: utf-8 -*-
"""Figures for the picking-a-board deck.

Seven diagrams. The two that carry the argument are fig_nre (cost per unit
against volume, where the lines cross) and fig_pi_prices (what happened to
the price of the same board over two years).

Numbers that are quoted from a vendor are marked in the deck's notes; the
NRE figures in fig_nre are orders of magnitude, not quotes, and the figure
says so on its face.
"""
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)))

INK, DARK, LIGHT = "#1a4f8b", "#12365f", "#e8eef7"
MID, ACCENT, GREEN, RED, GRAY = "#7ea2c8", "#c2410c", "#15803d", "#b91c1c", "#6b7280"
FONT = "Lato, 'Helvetica Neue', Helvetica, Arial, sans-serif"

PAL = ["#dbe6f3", "#dcf0e2", "#f6dde7", "#f1ecd8", "#e6e0f0"]
BOX = "#f7f8fa"


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def txt(x, y, s, size=15, anchor="start", fill=DARK, bold=False, italic=False, op=1.0):
    st = f'font-family="{FONT}" font-size="{size}" fill="{fill}"'
    if op != 1.0:
        st += f' opacity="{op}"'
    if bold:
        st += ' font-weight="700"'
    if italic:
        st += ' font-style="italic"'
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" {st}>{esc(s)}</text>'


def line(x1, y1, x2, y2, stroke=INK, w=2, dash=None, op=1.0, arrow=False):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    a = f' marker-end="url(#arw_{stroke[1:]})"' if arrow else ""
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{stroke}" stroke-width="{w}" stroke-linecap="round"{d}{a} opacity="{op}"/>')


def rect(x, y, w, h, fill="none", stroke=INK, sw=2, rx=0, dash=None, op=1.0):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d} opacity="{op}"/>')


def path(d, fill="none", stroke=INK, w=2, dash=None, op=1.0, arrow=False):
    ds = f' stroke-dasharray="{dash}"' if dash else ""
    a = f' marker-end="url(#arw_{stroke[1:]})"' if arrow else ""
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{w}"{ds}{a} opacity="{op}"/>'


DEFS = "".join(
    f'<marker id="arw_{c[1:]}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" '
    f'markerHeight="6.5" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>'
    for c in (INK, ACCENT, MID, GRAY, DARK, RED, GREEN))


def save(name, w, h, body):
    open(os.path.join(OUT, name), "w", encoding="utf-8").write(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}">\n<defs>{DEFS}</defs>\n'
        f'<rect width="{w}" height="{h}" fill="#ffffff"/>\n' + "\n".join(body) + "\n</svg>\n")
    print("wrote", name)


# =====================================================================
# 1 — what is actually on a dev board
# =====================================================================
def fig_board_anatomy():
    W, H = 1000, 470
    b = []

    # board outline
    b.append(rect(60, 60, 620, 350, "#ffffff", INK, 3, 10))
    b.append(txt(80, 88, "a dev board", 15, "start", GRAY, bold=True))

    # the chip
    b.append(rect(120, 120, 170, 170, PAL[0], INK, 3, 6))
    b.append(txt(205, 195, "the chip", 22, "middle", DARK, bold=True))
    b.append(txt(205, 222, "SoC or MCU", 15, "middle", GRAY))
    b.append(txt(205, 246, "~10-30% of BOM", 14, "middle", ACCENT, bold=True))

    # satellites
    sats = [
        (330, 110, "DRAM", "1-8 GB, often the", "single biggest line"),
        (330, 210, "flash", "eMMC or SPI NAND"),
        (330, 300, "power", "PMIC + 6-8 rails", "sequenced in order"),
        (120, 320, "crystal", "25 / 32k"),
    ]
    for s in sats:
        x, y = s[0], s[1]
        b.append(rect(x, y, 160, 80, BOX, MID, 2, 6))
        b.append(txt(x + 12, y + 30, s[2], 17, "start", DARK, bold=True))
        b.append(txt(x + 12, y + 52, s[3], 13, "start", GRAY))
        if len(s) > 4:
            b.append(txt(x + 12, y + 70, s[4], 13, "start", GRAY))

    # right column: the bits that make it a *board* rather than a chip
    b.append(rect(520, 100, 145, 90, PAL[2], RED, 2, 6))
    b.append(txt(532, 132, "debug", 17, "start", DARK, bold=True))
    b.append(txt(532, 155, "onboard probe", 13, "start", GRAY))
    b.append(txt(532, 176, "often > board", 13, "start", RED, bold=True))

    b.append(rect(520, 210, 145, 80, BOX, MID, 2, 6))
    b.append(txt(532, 240, "USB / PHY", 17, "start", DARK, bold=True))
    b.append(txt(532, 262, "connectors", 13, "start", GRAY))

    b.append(rect(520, 310, 145, 80, BOX, MID, 2, 6))
    b.append(txt(532, 340, "headers", 17, "start", DARK, bold=True))
    b.append(txt(532, 362, "the GPIO", 13, "start", GRAY))

    # right-hand commentary
    b.append(txt(710, 110, "Every block here is a", 18, "start", DARK))
    b.append(txt(710, 134, "decision somebody made", 18, "start", DARK))
    b.append(txt(710, 158, "for you:", 18, "start", DARK))

    for i, s in enumerate([
        "how much memory",
        "what it boots from",
        "how power is sequenced",
        "how you debug it",
        "what the pins are",
    ]):
        b.append(txt(720, 196 + i * 30, "\u2022", 16, "start", ACCENT))
        b.append(txt(740, 196 + i * 30, s, 16, "start", DARK))

    b.append(line(710, 356, 950, 356, MID, 1, dash="4,4"))
    b.append(txt(710, 382, "You are not buying a chip.", 16, "start", ACCENT, bold=True))
    b.append(txt(710, 406, "You are buying these", 16, "start", ACCENT, bold=True))
    b.append(txt(710, 430, "five answers.", 16, "start", ACCENT, bold=True))

    save("fig-board-anatomy.svg", W, H, b)


# =====================================================================
# 2 — the ladder of commitment
# =====================================================================
def fig_ladder():
    W, H = 1020, 530
    b = []
    rungs = [
        ("Dev board", "you buy it,\nit works", "$0", "the vendor", PAL[1]),
        ("Module / SOM", "you design the\ncarrier board", "~$3k", "shared", PAL[0]),
        ("Chip-down", "you design power,\nDDR, impedance", "~$40k", "you", PAL[3]),
        ("Custom silicon", "you design\nthe chip", "~$2M+", "you, alone", PAL[2]),
    ]
    x0, y0, bw, gap = 40, 100, 220, 20
    for i, (name, what, nre, risk, fill) in enumerate(rungs):
        x = x0 + i * (bw + gap)
        b.append(rect(x, y0, bw, 130, fill, INK, 2.5, 8))
        b.append(txt(x + bw / 2, y0 + 34, name, 19, "middle", DARK, bold=True))
        for j, ln in enumerate(what.split("\n")):
            b.append(txt(x + bw / 2, y0 + 66 + j * 22, ln, 15, "middle", GRAY))
        b.append(txt(x + bw / 2, y0 + 172, "NRE", 13, "middle", GRAY))
        b.append(txt(x + bw / 2, y0 + 198, nre, 22, "middle", ACCENT, bold=True))
        b.append(txt(x + bw / 2, y0 + 232, "risk sits with", 13, "middle", GRAY))
        b.append(txt(x + bw / 2, y0 + 254, risk, 16, "middle", DARK))

    # the two axes
    b.append(line(x0 + 30, 40, x0 + 4 * (bw + gap) - 90, 40, MID, 2, arrow=True))
    b.append(txt(x0 + 30, 30, "more of your engineering \u2192", 14, "start", GRAY, italic=True))
    b.append(line(x0 + 4 * (bw + gap) - 90, 66, x0 + 30, 66, ACCENT, 2, arrow=True))
    b.append(txt(x0 + 4 * (bw + gap) - 90, 86, "\u2190 more of someone else's", 14, "end", ACCENT, italic=True))

    b.append(line(40, 400, 980, 400, MID, 1, dash="4,4"))
    b.append(txt(40, 432, "Same silicon at every rung. What changes is how much of the circuit, the", 16, "start", DARK))
    b.append(txt(40, 456, "bring-up, the certification and the support you have agreed to own.", 16, "start", DARK))
    b.append(txt(40, 492, "The rung you can afford is not the rung with the lowest unit cost.", 17, "start", ACCENT, bold=True))
    b.append(txt(40, 518, "It is the rung whose risks you can actually carry.", 17, "start", ACCENT, bold=True))

    save("fig-ladder.svg", W, H, b)


# =====================================================================
# 3 — the money chart: cost per unit against volume
# =====================================================================
def fig_nre():
    W, H = 1020, 540
    b = []
    import math

    X0, X1 = 130, 960
    Y0, Y1 = 440, 90          # y=440 is $1, y=90 is $1e7
    XDEC, YDEC = 6, 7

    def px(u):
        return X0 + (math.log10(u) / XDEC) * (X1 - X0)

    def py(v):
        v = max(v, 1.0)
        return Y0 - (math.log10(v) / YDEC) * (Y0 - Y1)

    # the student region, drawn first so nothing hides behind it
    b.append(rect(X0, Y1, px(300) - X0, Y0 - Y1, "#f3f9f5", "none", 0, 0))
    b.append(txt((X0 + px(300)) / 2, Y0 - 62, "most student projects", 14, "middle", GREEN, bold=True))
    b.append(txt((X0 + px(300)) / 2, Y0 - 42, "live in here", 14, "middle", GREEN, bold=True))

    # grid
    pretty_x = ["1", "10", "100", "1k", "10k", "100k", "1M"]
    for d in range(XDEC + 1):
        x = X0 + d * (X1 - X0) / XDEC
        b.append(line(x, Y0, x, Y1, "#e9edf3", 1))
        b.append(txt(x, Y0 + 24, pretty_x[d], 13, "middle", GRAY))
    pretty_y = ["$1", "$10", "$100", "$1k", "$10k", "$100k", "$1M", "$10M"]
    for d in range(YDEC + 1):
        y = Y0 - d * (Y0 - Y1) / YDEC
        b.append(line(X0, y, X1, y, "#e9edf3", 1))
        b.append(txt(X0 - 14, y + 5, pretty_y[d], 13, "end", GRAY))

    b.append(txt(X0 - 14, 46, "cost per unit", 14, "end", DARK, bold=True))
    b.append(txt(X1, Y0 + 52, "units you will ever build \u2192", 15, "end", DARK, bold=True))
    b.append(txt(X0, 46, "illustrative orders of magnitude, not quotes \u2014 the crossings are the lesson",
                 13, "start", GRAY, italic=True))

    # the four rungs: (label, unit cost, NRE, colour)
    rungs = [
        ("dev board", 200.0, 0.0, GRAY),
        ("module", 120.0, 3e3, INK),
        ("chip-down", 60.0, 4e4, ACCENT),
        ("ASIC", 8.0, 2e6, GREEN),
    ]
    for name, unit, nre, col in rungs:
        d = []
        for k in range(0, 241):
            u = 10 ** (k / 40.0)
            d.append((px(u), py(nre / u + unit)))
        b.append(path("M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in d), stroke=col, w=3))

    # break-even markers
    crosses = [
        (3e3 / (200 - 120), "37"),
        ((4e4 - 3e3) / (120 - 60), "617"),
        ((2e6 - 4e4) / (60 - 8), "38k"),
    ]
    for u, lab in crosses:
        x = px(u)
        b.append(line(x, Y1, x, Y0, ACCENT, 1.5, dash="5,5", op=0.5))
        b.append(txt(x, Y0 - 8, lab, 13, "middle", ACCENT, bold=True))

    # legend, top right where nothing is plotted
    lx, ly = 690, 120
    b.append(rect(lx - 16, ly - 26, 300, 132, "#ffffff", "#e9edf3", 1.5, 6, op=0.95))
    for i, (name, unit, nre, col) in enumerate(rungs):
        yy = ly + i * 30
        b.append(line(lx, yy, lx + 38, yy, col, 3))
        b.append(txt(lx + 50, yy + 5, name, 15, "start", DARK))

    save("fig-nre.svg", W, H, b)


# =====================================================================
# 4 — the price of the same board, launch vs now
# =====================================================================
def fig_pi_prices():
    W, H = 1000, 500
    b = []
    rows = [
        ("Pi 4   1 GB", 35, 35),
        ("Pi 5   4 GB", 60, 130),
        ("Pi 5   8 GB", 80, 200),
        ("Pi 5  16 GB", 120, 385),
    ]
    X0, X1 = 290, 830
    MAXV = 420.0
    SCALE = (X1 - X0) / MAXV

    def bx(v):
        return v * SCALE

    # grid
    for g in range(0, 401, 100):
        x = X0 + bx(g)
        b.append(line(x, 84, x, 396, "#e9edf3", 1))
        b.append(txt(x, 418, f"${g}", 13, "middle", GRAY))

    # legend
    b.append(rect(X0, 46, 20, 12, "#e9edf3", MID, 1.5, 3))
    b.append(txt(X0 + 28, 58, "launch price", 13, "start", GRAY))
    b.append(rect(X0 + 150, 46, 20, 12, PAL[2], RED, 1.5, 3))
    b.append(txt(X0 + 178, 58, "Nov 2026", 13, "start", RED, bold=True))

    y = 100
    for name, launch, now in rows:
        b.append(txt(X0 - 24, y + 40, name, 18, "end", DARK, bold=True))
        # launch bar
        b.append(rect(X0, y, max(bx(launch), 3), 18, "#e9edf3", MID, 1.5, 3))
        b.append(txt(X0 + max(bx(launch), 3) + 10, y + 14, f"${launch}", 14, "start", GRAY))
        # now bar
        b.append(rect(X0, y + 26, max(bx(now), 3), 18, PAL[2], RED, 1.5, 3))
        col = RED if now > launch * 1.2 else GRAY
        b.append(txt(X0 + max(bx(now), 3) + 10, y + 40, f"${now}", 15, "start", col, bold=True))
        y += 80

    b.append(line(60, 440, 940, 440, MID, 1, dash="4,4"))
    b.append(txt(60, 468, "Same family. Same vendor. Same month. The 1 GB board did not move at all.", 16, "start", DARK))
    b.append(txt(60, 494, "The 16 GB board went up 3.2\u00d7. The only variable is how much DRAM is on it.", 16, "start", ACCENT, bold=True))

    save("fig-pi-prices.svg", W, H, b)


# =====================================================================
# 5 — same money, different universes
# =====================================================================
def fig_two_boards():
    W, H = 1000, 470
    b = []
    cols = [
        (40, "Pi 4, 1 GB", "$35", PAL[0], INK, [
            ("memory", "1 GB DRAM"),
            ("MMU", "yes"),
            ("clock", "1.5 GHz, 4 cores"),
            ("software", "Linux, Python, TCP/IP"),
            ("Ethernet", "gigabit, built in"),
            ("a pin is", "not yours to time"),
            ("fails at", "a 50 \u00b5s deadline"),
        ]),
        (520, "STM32F407 board", "~$25", PAL[3], ACCENT, [
            ("memory", "192 KB SRAM"),
            ("MMU", "no"),
            ("clock", "168 MHz, 1 core"),
            ("software", "bare metal, or an RTOS"),
            ("Ethernet", "MAC only, needs a PHY"),
            ("a pin is", "yours to the cycle"),
            ("fails at", "a TCP stack and a filesystem"),
        ]),
    ]
    for x, name, price, fill, col, rows in cols:
        b.append(rect(x, 50, 440, 330, fill, col, 2.5, 8))
        b.append(txt(x + 20, 84, name, 21, "start", DARK, bold=True))
        b.append(txt(x + 420, 84, price, 21, "end", col, bold=True))
        for i, (k, v) in enumerate(rows):
            yy = 126 + i * 36
            b.append(txt(x + 20, yy, k, 14, "start", GRAY))
            b.append(txt(x + 150, yy, v, 15, "start", DARK))
            if i < len(rows) - 1:
                b.append(line(x + 20, yy + 14, x + 420, yy + 14, col, 0.7, op=0.25))

    b.append(txt(500, 220, "vs", 22, "middle", GRAY, bold=True))
    b.append(line(40, 404, 960, 404, MID, 1, dash="4,4"))
    b.append(txt(40, 434, "Same order of money. Nothing else in common.", 18, "start", ACCENT, bold=True))
    b.append(txt(40, 460, "A price is not a position on a single axis.", 16, "start", DARK))

    save("fig-two-boards.svg", W, H, b)


# =====================================================================
# 6 — two kinds of dev board
# =====================================================================
def fig_two_kinds():
    W, H = 1000, 480
    b = []
    left = (40, "THE ADVERTISEMENT", INK, PAL[0], [
        ("its job", "get you to design\na custom board"),
        ("price is", "a marketing budget"),
        ("schematic", "published \u2014 it is\nthe instruction manual"),
        ("lifetime", "until the next chip"),
        ("BOM goes up", "price stays put"),
        ("you are", "the design win"),
    ])
    right = (520, "THE PRODUCT", ACCENT, PAL[2], [
        ("its job", "make money on\nevery board"),
        ("price is", "cost + margin"),
        ("schematic", "published, but you\nare not the target"),
        ("lifetime", "10 years, with a\npublished end date"),
        ("BOM goes up", "so does the price"),
        ("you are", "the customer"),
    ])

    for x, title, col, fill, rows in (left, right):
        b.append(rect(x, 46, 440, 366, fill, col, 2.5, 8))
        b.append(txt(x + 220, 82, title, 17, "middle", col, bold=True))
        for i, (k, v) in enumerate(rows):
            yy = 124 + i * 50
            b.append(txt(x + 20, yy, k, 14, "start", GRAY))
            for j, ln in enumerate(v.split("\n")):
                b.append(txt(x + 150, yy + j * 20, ln, 15, "start", DARK))
            if i < len(rows) - 1:
                b.append(line(x + 20, yy + 30, x + 420, yy + 30, col, 0.7, op=0.22))

    b.append(txt(40, 446, "One test separates them: when the silicon gets more expensive, what happens to the price?", 17, "start", ACCENT, bold=True))
    b.append(txt(40, 472, "The advertisement absorbs it. The product passes it through.", 16, "start", DARK))

    save("fig-two-kinds.svg", W, H, b)


# =====================================================================
# 7 — the procedure
# =====================================================================
def fig_decision():
    W, H = 1000, 500
    b = []
    steps = [
        ("1", "What must the software do?", "fixes memory and MMU \u2014 fixes the tier", INK, PAL[0]),
        ("2", "What must happen at what speed?", "fixes the interfaces, and whether\nbit-banging is even possible", INK, PAL[0]),
        ("3", "How many will ever exist?", "fixes dev board vs module vs\nchip-down vs silicon", ACCENT, PAL[3]),
        ("4", "Who eats it if this fails?", "fixes the vendor, and whether\nyou need a product or a sample", ACCENT, PAL[3]),
    ]
    y = 70
    for num, q, sub, col, fill in steps:
        b.append(rect(60, y, 560, 86, fill, col, 2, 8))
        b.append(txt(84, y + 52, num, 26, "start", col, bold=True))
        b.append(txt(120, y + 34, q, 18, "start", DARK, bold=True))
        for j, ln in enumerate(sub.split("\n")):
            b.append(txt(120, y + 56 + j * 19, ln, 13, "start", GRAY))
        if num != "4":
            b.append(line(340, y + 86, 340, y + 102, MID, 2, arrow=True))
        y += 102

    b.append(rect(660, 70, 300, 174, "#eef7f0", GREEN, 2.5, 8, dash="6,4"))
    b.append(txt(680, 100, "and then, honestly:", 15, "start", GREEN, bold=True))
    b.append(txt(680, 132, "What is this team", 17, "start", DARK, bold=True))
    b.append(txt(680, 156, "actually good at?", 17, "start", DARK, bold=True))
    b.append(txt(680, 190, "Because that is the", 14, "start", GRAY))
    b.append(txt(680, 210, "burden you can carry.", 14, "start", GRAY))
    b.append(txt(680, 232, "The others you cannot.", 14, "start", GRAY))

    b.append(txt(660, 300, "The order matters.", 16, "start", ACCENT, bold=True))
    b.append(txt(660, 326, "Question 1 eliminates", 15, "start", DARK))
    b.append(txt(660, 348, "most of the catalogue", 15, "start", DARK))
    b.append(txt(660, 370, "before you ever read", 15, "start", DARK))
    b.append(txt(660, 392, "a spec sheet.", 15, "start", DARK))

    save("fig-decision.svg", W, H, b)


if __name__ == "__main__":
    fig_board_anatomy()
    fig_ladder()
    fig_nre()
    fig_pi_prices()
    fig_two_boards()
    fig_two_kinds()
    fig_decision()
