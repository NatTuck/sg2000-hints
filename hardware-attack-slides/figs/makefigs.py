# -*- coding: utf-8 -*-
"""Generate the Rowhammer deck's figures as standalone SVG.

Opening animation (six stepped frames, 8-bit toy rows):

  fig-open-1.svg   two rows at rest, every cell comfortably above or below threshold
  fig-open-2.svg   one write: the wordline pulses, one cell charges to full
  fig-open-3.svg   the pulse ends; the neighbouring cell loses a sliver
  fig-open-4.svg   refresh: everything restored -- except that sliver
  fig-open-5.svg   many writes: the deficit compounds
  fig-open-6.svg   the bit has flipped, and the program never wrote to that row

Body figures:

  fig-cell.svg        the 1T1C cell as a circuit, not as a storage cost
  fig-row.svg         what a "row" physically is, and why adjacency is geometric
  fig-rowbuffer.svg   a row hit vs a row conflict, and why the attack needs the latter
  fig-hierarchy.svg   channel -> rank -> chip -> bank -> subarray -> row
  fig-refresh.svg     the 64 ms deadline: sag, full restore, sag again
  fig-refresh-flip.svg  the same window, but the sag is sampled past the decision point
  fig-coupling.svg    mechanism one: charge coupled between parallel wordlines
  fig-trapping.svg    mechanism two: charge trapped in the gate oxide
  fig-trh.svg         the threshold is a distribution, and the attack targets its tail
  fig-rowpress.svg    RowPress: many short activations vs one long hold
  fig-pte.svg         the page table entry, and the bit that moves a frame
  fig-template.svg    Drammer's templating loop

Run:  python3 makefigs.py
"""
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)))

INK    = "#1a4f8b"
DARK   = "#12365f"
LIGHT  = "#e8eef7"
MID    = "#8193a8"
ACCENT = "#c2410c"
GREEN  = "#15803d"
RED    = "#b91c1c"
GRAY   = "#6b7280"
WARM   = "#fbeadf"
COOL   = "#eef4fb"
WARM2  = "#fbe4e4"
RULE   = "#dbe3ee"
FONT   = "Lato, 'Helvetica Neue', Helvetica, Arial, sans-serif"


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


def P(d, fill="none", stroke=INK, sw=2, dash=None, op=1.0):
    ds = ' stroke-dasharray="%s"' % dash if dash else ""
    return ('<path d="%s" fill="%s" stroke="%s" stroke-width="%.1f" '
            'stroke-linecap="round" stroke-linejoin="round"%s opacity="%.2f"/>'
            % (d, fill, stroke, sw, ds, op))


def wrap(w, h, body, title=None, bg=None):
    """Wrap a body in an <svg>.

    `bg`, if given, paints a full-bleed plate behind everything. This matters
    for the stepped opening frames, which are stacked in an `.r-stack`: without
    an opaque plate each frame is transparent except for its own marks, so the
    frames underneath show through and the whole stack reads as noise.
    """
    defs = ['<defs>']
    for col in (INK, ACCENT, RED, GREEN, GRAY, DARK, MID):
        defs.append(
            '<marker id="a%s" viewBox="0 0 10 10" refX="9" refY="5" '
            'markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
            '<path d="M 0 0 L 10 5 L 0 10 z" fill="%s"/></marker>'
            % (col[1:], col))
    defs.append('</defs>')
    plate = ""
    if bg:
        plate = ('<rect x="0" y="0" width="%d" height="%d" fill="%s"/>'
                 % (w, h, bg))
    t = ""
    if title:
        t = T(w / 2, 38, title, 20, "middle", INK, bold=True)
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
            'viewBox="0 0 %d %d">\n%s\n%s\n%s\n%s</svg>\n'
            % (w, h, w, h, "\n".join(defs), plate, t, body))


# ===========================================================================
# The opening animation.
#
# A toy DRAM, two rows of eight cells. Each cell is drawn as a charge bar
# against a decision threshold. A cell above the threshold reads 1; below it,
# 0. The threshold line is the whole point: it is why a *small* loss of charge
# eventually becomes a flipped bit.
#
# The physics being shown is the honest one: capacitive coupling is AC-coupled,
# so a wordline pulse injects a sliver of charge and the return edge takes part
# of it back. The victim never "steps up" -- it sags a little, and refresh
# restores it imperfectly, so the deficit compounds.
# ===========================================================================

# charge levels as a fraction of full, 0.0 .. 1.0
# bit values: row0 = 0 1 1 0 0 0 0 1   row1 = 1 0 0 1 0 1 0 1
ROW0_BITS = [0, 1, 1, 0, 0, 0, 0, 1]
ROW1_BITS = [1, 0, 0, 1, 0, 1, 0, 1]
VICTIM_COL = 3          # the cell under bit 3 of row 1
AGG_BIT = 3             # the bit the program writes, in row 0

FULL_1 = 0.92
FULL_0 = 0.08
THRESH = 0.50


def _levels(bits):
    return [FULL_1 if b else FULL_1 * 0 + FULL_1 if False else (FULL_1 if b else 0.10)
            for b in bits]


def charge_frame(step):
    """Return (row0_levels, row1_charge, wordline_state, annotations).

    step 1: at rest
    step 2: wordline 0 pulsed high, cell (0,3) charging
    step 3: pulse ended, victim lost a sliver
    step 4: after refresh -- restored, but not quite
    step 5: many cycles -- deficit compounded
    step 6: the bit has flipped
    """
    r0 = [FULL_1 if b else 0.10 for b in ROW0_BITS]
    r1 = [FULL_1 if b else 0.10 for b in ROW1_BITS]
    wl = "idle"
    note = None

    # The victim starts as whatever ROW1_BITS says it is. It is a 1, and the
    # whole story is how it decays toward 0.
    start = FULL_1 if ROW1_BITS[VICTIM_COL] else 0.10
    assert start > THRESH, "the victim must start as a 1 for the story to work"

    if step == 1:
        r1[VICTIM_COL] = start
    elif step == 2:
        r0[VICTIM_COL] = 1.00          # charging to full
        r1[VICTIM_COL] = start         # untouched: the write does not reach row 1
        wl = "high"
        note = "write"
    elif step == 3:
        r0[VICTIM_COL] = FULL_1
        r1[VICTIM_COL] = start - 0.06  # a sliver couples out
        wl = "falling"
        note = "couple"
    elif step == 4:
        r0[VICTIM_COL] = FULL_1
        r1[VICTIM_COL] = start - 0.02  # refresh restores most of it, not all
        wl = "idle"
        note = "refresh"
    elif step == 5:
        r0[VICTIM_COL] = FULL_1
        r1[VICTIM_COL] = start - 0.30  # compounding, still above threshold
        wl = "high"
        note = "many"
    elif step == 6:
        r0[VICTIM_COL] = FULL_1
        r1[VICTIM_COL] = start - 0.58  # below threshold: the bit is now 0
        wl = "falling"
        note = "flipped"

    return r0, r1, wl, note


def fig_open(step):
    w, h = 940, 470
    b = []

    colw, cellh = 74, 116
    x0 = 132
    y_row0 = 150          # top of the row-0 charge bars
    y_row1 = 320

    def cell_box(x, y, lvl, bit, highlight=None, is_victim=False):
        out = []
        # the charge bar
        barh = (cellh - 16) * lvl
        fill = COOL
        if lvl >= THRESH:
            out.append(R(x, y, colw, cellh, "#ffffff", MID, 1.4, 4))
            out.append(R(x + 5, y + cellh - 5 - barh, colw - 10, barh,
                         "#cfe0f2", "none", 0, 2))
            out.append(R(x + 5, y + cellh - 5 - barh, colw + 0 - 10, barh,
                         "none", INK, 1.4, 2))
        else:
            out.append(R(x, y, colw, cellh, "#ffffff", MID, 1.4, 4))
            out.append(R(x + 5, y + cellh - 5 - barh, colw - 10, barh,
                         "#fbe4e4", "none", 0, 2))
            out.append(R(x + 5, y + cellh - 5 - barh, colw - 10, barh,
                         "none", RED, 1.4, 2))

        # the threshold line, drawn across the cell
        ty = y + cellh - 5 - (cellh - 16) * THRESH
        out.append(L(x + 2, ty, x + colw - 2, ty, ACCENT, 1.6, dash="5 3"))

        # the bit it currently reads as
        rd = 1 if lvl >= THRESH else 0
        out.append(T(x + colw / 2, y + cellh + 22, str(rd), 18, "middle",
                     INK if rd else RED, bold=True))
        if highlight:
            out.append(R(x - 4, y - 4, colw + 8, cellh + 8, "none", highlight, 2.6, 6))
        return out

    # row labels
    b.append(T(x0 - 18, y_row0 + cellh / 2 + 5, "row 0", 15, "end", INK, bold=True))
    b.append(T(x0 - 18, y_row1 + cellh / 2 + 5, "row 1", 15, "end", RED, bold=True))

    # the wordlines themselves: the conductor each row hangs from
    r0, r1, wl, note = charge_frame(step)

    wl0_col = {"idle": MID, "high": ACCENT, "falling": ACCENT}[wl]
    wl0_w = 6 if wl != "idle" else 2.4
    b.append(L(x0 - 10, y_row0 - 16, x0 + 8 * colw + 4, y_row0 - 16, wl0_col, wl0_w))
    b.append(T(x0 - 10, y_row0 - 24, "wordline 0", 12, fill=MID if wl == "idle" else ACCENT,
               bold=(wl != "idle")))
    # Always label the wordline's state, so the annotation does not disappear
    # on the frames where the pulse is falling.
    if wl == "high":
        b.append(T(x0 + 8 * colw + 16, y_row0 - 12, "VPP", 13, fill=ACCENT, bold=True))
    else:
        b.append(T(x0 + 8 * colw + 16, y_row0 - 12, "0 V", 12, fill=MID))

    b.append(L(x0 - 10, y_row1 - 16, x0 + 8 * colw + 4, y_row1 - 16, MID, 2.4))
    b.append(T(x0 - 10, y_row1 - 24, "wordline 1", 12, fill=MID))

    # the two wordlines are close together: draw the coupling gap
    b.append(L(x0 + 8 * colw + 30, y_row0 - 16, x0 + 8 * colw + 30, y_row1 - 16,
               ACCENT if note == "couple" else MID, 1.4,
               dash="5 4", op=1.0 if note == "couple" else 0.5))
    b.append(T(x0 + 8 * colw + 40, (y_row0 + y_row1) / 2 - 4,
               "\u2248 40 nm apart", 12, "start",
               ACCENT if note == "couple" else GRAY,
               bold=(note == "couple")))

    for i in range(8):
        x = x0 + i * colw
        hl0 = ACCENT if (step == 2 and i == VICTIM_COL) else None
        b.extend(cell_bar(x, y_row0, r0[i], hl0))
    for i in range(8):
        x = x0 + i * colw
        hl1 = RED if (step >= 3 and i == VICTIM_COL) else None
        b.extend(cell_bar(x, y_row1, r1[i], hl1))

    # column index
    for i in range(8):
        b.append(T(x0 + i * colw + colw / 2, y_row0 - 40, "b%d" % i, 11, "middle", GRAY))

    # The per-frame caption lives in the slide text, not in the SVG: text baked
    # into a picture cannot be selected, searched, or read by a screen reader,
    # and it collides with the slide's own text as soon as the figure is scaled.
    # The frame carries only the diagram.

    # the key, only on frame 1
    if step == 1:
        kx = x0 + 8 * colw + 40
        b.append(L(x0 + 8 * colw + 40, y_row0 + 20, x0 + 8 * colw + 74, y_row0 + 20,
                   ACCENT, 1.6, dash="5 3"))
        b.append(T(x0 + 8 * colw + 82, y_row0 + 24, "threshold", 12, fill=ACCENT))

    # The opening frames are stacked in an .r-stack, so each one needs an
    # opaque plate: without it the frames behind show through the gaps and
    # the slide reads as a pile of overlapping text and strokes.
    return wrap(880, 470, "\n".join(b), bg="#ffffff")


def cell_bar(x, y, lvl, highlight=None):
    """One cell: a charge bar, a threshold line, and the bit it reads as."""
    colw, cellh = 74, 116
    out = []
    barh = (cellh - 16) * lvl
    above = lvl >= THRESH
    out.append(R(x, y, colw, cellh, "#ffffff", MID, 1.4, 4))
    out.append(R(x + 6, y + cellh - 6 - barh, colw - 12, barh,
                 "#cfe0f2" if above else "#f7dcdc", "none", 0, 2))
    out.append(R(x + 6, y + cellh - 6 - barh, colw - 12, barh,
                 "none", INK if above else RED, 1.3, 2))
    ty = y + cellh - 6 - (cellh - 16) * THRESH
    out.append(L(x + 2, ty, x + colw - 2, ty, ACCENT, 1.5, dash="5 3"))
    rd = 1 if above else 0
    out.append(T(x + colw / 2, y + cellh + 22, str(rd), 17, "middle",
                 INK if above else RED, bold=True))
    if highlight:
        out.append(R(x - 4, y - 4, colw + 8, cellh + 8, "none", highlight, 2.4, 6))
    return out


# ------------------------------------------------------------------ fig-cell
def fig_cell():
    w, h = 940, 460
    b = []
    b.append(L(90, 96, 850, 96))
    b.append(T(74, 101, "WL", 15, "end", INK, bold=True))
    b.append(T(850, 76, "0 V \u2192 VPP (\u2248 2.5\u20133 V) to open",
               13, "end", ACCENT, bold=True))

    xg = 420
    b.append(L(xg, 96, xg, 130))
    b.append(R(xg - 46, 130, 92, 28, LIGHT, INK, 2, 3))
    b.append(T(xg, 149, "access", 12, "middle", INK, bold=True))

    b.append(L(240, 144, xg - 46, 144, INK, 2))
    b.append(L(xg + 46, 144, 700, 144, INK, 2))
    b.append(L(240, 158, 240, 392))
    b.append(L(240, 392, 700, 392))
    b.append(T(240, 412, "BL", 15, "middle", INK, bold=True))

    b.append(L(700, 158, 700, 236))
    b.append(L(646, 236, 754, 236, INK, 5))
    b.append(L(646, 252, 754, 252, INK, 5))
    b.append(L(700, 252, 700, 330))
    b.append(L(672, 330, 728, 330, INK, 3))
    b.append(L(682, 342, 718, 342, INK, 3))
    b.append(L(694, 354, 706, 354, INK, 3))

    b.append(T(776, 232, "Cs \u2248 10\u201325 fF", 15, fill=ACCENT, bold=True))
    b.append(T(776, 254, "the bit is this charge", 13, fill=GRAY))
    b.append(T(776, 276, "a few tens of fC", 13, fill=ACCENT))

    # The takeaway sits below the bitline, not on it: at y=400 the baseline
    # landed on the BL rail at y=392 and the wire struck through the words.
    b.append(T(470, 430, "The bit is not a logic level. It is an amount of charge, "
                         "and it is small.", 14, "middle", DARK, bold=True))
    return wrap(w, h, "\n".join(b))


# ------------------------------------------------------------------- fig-row
def fig_row():
    # 940x400 rather than 940x470: the slide that uses this figure also carries
    # three paragraphs of prose, and at the old height the last one ran off the
    # bottom of the slide. Tighter row pitch and margins buy back 70px of canvas
    # so the figure can be displayed smaller without shrinking its labels.
    w, h = 940, 400
    b = []
    x0, x1 = 90, 880
    rows = 9
    y0, dy = 56, 30
    for i in range(0, 15):
        x = 150 + i * 50
        b.append(L(x, y0 - 8, x, y0 + (rows - 1) * dy + 26, MID, 1.2, op=0.55))
    for r in range(rows):
        y = y0 + r * dy
        if r == 3:
            b.append(L(x0, y, x1, y, INK, 4))
        elif r == 2:
            b.append(L(x0, y, x1, y, RED, 2, dash="7 5"))
        elif r == 4:
            b.append(L(x0, y, x1, y, RED, 2, dash="7 5"))
        else:
            b.append(L(x0, y, x1, y, MID, 1.6, op=0.7))
    b.append(T(x0 - 14, y0 + 3 * dy + 5, "WL n", 14, "end", INK, bold=True))
    b.append(T(x0 - 14, y0 + 2 * dy + 5, "WL n\u22121", 13, "end", RED))
    b.append(T(x0 + 8, y0 + 4 * dy - 6, "WL n+1", 13, fill=RED))

    b.append(T(470, 30, "adjacent rows are long parallel conductors, a few tens of nm apart",
               15, "middle", DARK, bold=True))

    b.append(L(x1 + 6, y0 + 2 * dy, x1 + 6, y0 + 3 * dy, GRAY, 1.5))
    b.append(L(x1 + 6, y0 + 2 * dy, x1 + 16, y0 + 2 * dy, GRAY, 1.5))
    b.append(L(x1 + 6, y0 + 3 * dy, x1 + 16, y0 + 3 * dy, GRAY, 1.5))
    b.append(T(x1 + 22, y0 + 2 * dy + 14, "pitch", 12, fill=GRAY))
    b.append(T(x1 + 22, y0 + 2 * dy + 30, "\u2248 40 nm", 12, fill=GRAY))

    b.append(T(x0, y0 + rows * dy + 30, "you own this row", 14, fill=INK, bold=True))
    b.append(T(x0, y0 + rows * dy + 52, "8,192 cells, one per column", 13, fill=GRAY))
    b.append(T(x1, y0 + rows * dy + 30, "these are the neighbours", 14, "end", RED, bold=True))
    b.append(T(x1, y0 + rows * dy + 52, "not in your page table at all", 13, "end", GRAY))
    return wrap(w, h, "\n".join(b))


# ------------------------------------------------------------- fig-rowbuffer
def fig_rowbuffer():
    w, h = 940, 440
    b = []
    b.append(T(60, 58, "a row hit: the row is already open", 15, fill=GREEN, bold=True))
    y = 90
    b.append(R(60, y, 150, 32, LIGHT, INK, 1.6, 3))
    b.append(T(135, y + 22, "ACT row n", 12, "middle", INK, bold=True))
    for x in (214, 274, 334):
        b.append(R(x, y, 54, 32, "#dcf0e2", GREEN, 1.6, 3))
        b.append(T(x + 27, y + 22, "CAS", 12, "middle", GREEN, bold=True))
    b.append(T(60, y + 52, "the sense amplifiers already hold the row", 12, fill=GRAY))
    b.append(T(400, y + 22, "the row stays open", 13, fill=GREEN, bold=True))

    b.append(T(60, 206, "a row conflict: precharge, then activate again",
               15, fill=RED, bold=True))
    y2 = 238
    b.append(R(60, y2, 34, 32, "#eef1f5", GRAY, 1.6, 3))
    b.append(T(77, y2 + 22, "PRE", 11, "middle", GRAY, bold=True))
    b.append(R(96, y2, 30, 32, "#eef1f5", GRAY, 1.2, 3, dash="3 3"))
    b.append(R(130, y2, 100, 32, LIGHT, INK, 1.6, 3))
    b.append(T(180, y2 + 22, "ACT row m", 12, "middle", INK, bold=True))
    b.append(R(234, y2, 76, 32, "#eef1f5", GRAY, 1.2, 3, dash="3 3"))
    b.append(T(272, y2 + 22, "tRCD", 11, "middle", GRAY))
    b.append(R(314, y2, 54, 32, "#dcf0e2", GREEN, 1.6, 3))
    b.append(T(341, y2 + 22, "CAS", 12, "middle", GREEN, bold=True))
    b.append(L(60, y2 + 50, 368, y2 + 50, RED, 1.6))
    b.append(L(60, y2 + 45, 60, y2 + 55, RED, 1.6))
    b.append(T(210, y2 + 70, "a row conflict costs both", 12, "middle", RED, bold=True))

    b.append(T(60, 374, "An access to a closed row costs an activate. A different row "
                        "in the same bank costs a precharge too.", 14, fill=DARK, bold=True))
    b.append(T(60, 400, "The memory controller reorders to avoid these \u2014 which is "
                        "why hammering has to fight it.", 13, fill=GRAY))
    return wrap(w, h, "\n".join(b))


# ------------------------------------------------------------- fig-hierarchy
def fig_hierarchy():
    w, h = 940, 470
    b = []
    boxes = [
        ("channel", 40, 68, 860, 360, "#f7fafd", MID, "one bus, two on a desktop"),
        ("rank", 68, 96, 804, 300, COOL, MID, "the chips that answer together"),
        ("chip", 96, 124, 748, 240, "#ffffff", MID, "8 bits of every 64-bit word"),
        ("bank", 124, 152, 692, 180, COOL, INK, "one row buffer per bank"),
        ("subarray", 152, 180, 636, 120, "#f7fafd", MID, "adjacency lives here"),
    ]
    for name, x, y, ww, hh, fill, stroke, note in boxes:
        b.append(R(x, y, ww, hh, fill, stroke, 1.6, 6))
        b.append(T(x + 14, y + 24, name, 15, fill=DARK, bold=True))
        b.append(T(x + ww - 14, y + 24, note, 11, "end", GRAY))

    x0, y0, ww = 196, 226, 520
    for i in range(9):
        x = x0 + i * (ww / 8.0)
        b.append(L(x, y0, x, y0 + 96, MID, 1.1, op=0.5))
    for r in range(4):
        b.append(L(x0, y0 + 16 + r * 22, x0 + ww, y0 + 24 + r * 22, MID, 1.4, op=0.8))
    b.append(L(x0, y0 + 18, x0 + ww, y0 + 18, INK, 2))
    b.append(T(x0 + ww + 12, y0 + 22, "row", 12, fill=INK, bold=True))
    b.append(T(x0, y0 + 112, "column", 12, fill=GRAY))
    b.append(T(470, 442, "An address picks a channel, a rank, a chip, a bank, a row, "
                         "a column \u2014 in an order nobody publishes.", 14,
               "middle", DARK, bold=True))
    return wrap(w, h, "\n".join(b))


# -------------------------------------------------------------- fig-refresh
def fig_refresh():
    """A cell's charge sagging across one 64 ms refresh window.

    The restore comes all the way back to the reference level: a refresh is a
    destructive read plus a write-back, so the cell ends up as fully charged as
    a write would leave it. The window is a deadline, not a slow repair, and
    nothing accumulates from one window to the next.

    Pure diagram: no prose baked in. The words belong on the slide, where they
    stay selectable and reflow with the layout.
    """
    w, h = 940, 300
    b = []
    x0, x1 = 110, 830
    y_axis = 252
    y_full = 92          # a freshly written 1
    y_thresh = 200       # the sense amp's decision point
    y_sag = 182          # just before refresh -- close, but not across
    xr = x0 + (x1 - x0) * 0.72      # refresh lands here
    sag = y_sag - y_full            # how far the cell falls in one window

    # the reference level: what "fully charged" looks like
    b.append(L(x0, y_full, x1, y_full, MID, 1.2, dash="3 5"))

    # the window
    b.append(L(x0, y_axis, x1, y_axis, INK, 2))
    b.append(L(x0, y_axis - 6, x0, y_axis + 6, INK, 1.6))
    b.append(L(x1, y_axis - 6, x1, y_axis + 6, INK, 1.6))
    b.append(T(x0, y_axis + 26, "0", 12, "middle", GRAY))
    b.append(T(x1, y_axis + 26, "64 ms", 12, "middle", GRAY))

    # the decision point
    b.append(L(x0, y_thresh, x1, y_thresh, ACCENT, 1.8, dash="6 4"))
    b.append(T(x1 + 12, y_thresh + 4, "decision point", 12, fill=ACCENT))

    # the charge: written full, leaking across the window, restored to full
    b.append(P("M %d %d L %d %d" % (x0, y_full, xr, y_sag), "none", INK, 3))
    b.append(L(xr, y_sag, xr, y_full, GREEN, 3))               # the restore
    # and it starts again, at the same rate, into the next window
    b.append(P("M %d %d L %d %d" % (xr, y_full, x1,
                                    y_full + sag * (x1 - xr) / (xr - x0)),
               "none", INK, 3))

    # refresh marker
    b.append(L(xr, y_axis, xr, y_sag - 10, GREEN, 1.4, dash="5 4"))
    b.append(T(xr + 8, y_full - 14, "refresh", 12, "start", GREEN, bold=True))

    b.append(T(x0, 44, "stored charge", 13, fill=INK, bold=True))
    return wrap(w, h, "\n".join(b))


# --------------------------------------------------------- fig-refresh-flip
def fig_refresh_flip():
    """The same window, with the cell already past the decision point.

    The sense amp samples the sagging cell, decides 0, and writes a 0 back:
    refresh does not repair the cell, it commits whatever it read. Same axes as
    fig-refresh so the pair reads as one story.
    """
    w, h = 940, 300
    b = []
    x0, x1 = 110, 830
    y_axis = 252
    y_full = 92          # a freshly written 1
    y_thresh = 190       # the sense amp's decision point
    y_res = 224          # what is left in the cell when refresh samples it
    y_zero = 238         # the 0 level: no charge at all
    xr = x0 + (x1 - x0) * 0.72
    x_cross = x0 + (y_thresh - y_full) * (xr - x0) / (y_res - y_full)

    # the reference level
    b.append(L(x0, y_full, x1, y_full, MID, 1.2, dash="3 5"))

    # the window
    b.append(L(x0, y_axis, x1, y_axis, INK, 2))
    b.append(L(x0, y_axis - 6, x0, y_axis + 6, INK, 1.6))
    b.append(L(x1, y_axis - 6, x1, y_axis + 6, INK, 1.6))
    b.append(T(x0, y_axis + 26, "0", 12, "middle", GRAY))
    b.append(T(x1, y_axis + 26, "64 ms", 12, "middle", GRAY))

    # the decision point
    b.append(L(x0, y_thresh, x1, y_thresh, ACCENT, 1.8, dash="6 4"))
    b.append(T(x1 + 12, y_thresh + 4, "decision point", 12, fill=ACCENT))

    # the charge: full, sagging past the decision point, sampled at refresh
    b.append(P("M %d %d L %d %d" % (x0, y_full, xr, y_res), "none", INK, 3))
    b.append(C(x_cross, y_thresh, 4.5, RED))
    b.append(T(x_cross + 12, y_thresh - 14, "crossed before the sample",
               12, fill=RED, bold=True))

    # the sense amp decides 0, and the write-back leaves the cell empty
    b.append(L(xr, y_res, xr, y_zero, RED, 3))
    b.append(L(xr, y_zero, x1, y_zero, RED, 3))
    b.append(T(xr + 12, y_zero - 10, "written back as a 0", 12, fill=RED, bold=True))

    # refresh marker
    b.append(L(xr, y_axis, xr, y_res - 8, GREEN, 1.4, dash="5 4"))
    b.append(T(xr, y_res - 18, "refresh", 12, "middle", GREEN, bold=True))

    b.append(T(x0, 44, "stored charge", 13, fill=INK, bold=True))
    return wrap(w, h, "\n".join(b))


def fig_coupling():
    w, h = 940, 440
    b = []
    y1, y2 = 140, 258
    b.append(L(80, y1, 860, y1, INK, 6))
    b.append(T(64, y1 + 5, "WL n", 14, "end", INK, bold=True))
    b.append(T(90, y1 - 24, "driven 0 V \u2194 3 V, once per activate", 13,
               fill=ACCENT, bold=True))

    b.append(L(80, y2, 860, y2, RED, 6))
    b.append(T(64, y2 + 5, "WL n+1", 13, "end", RED, bold=True))
    b.append(T(90, y2 + 34, "held at 0 V \u2014 never addressed", 13, fill=RED))

    for x in (320, 490, 660):
        b.append(L(x, y1 + 4, x, y2 - 42, ACCENT, 1.5, dash="5 4"))
        b.append(L(x - 24, y2 - 42, x + 24, y2 - 42, ACCENT, 2.6))
        b.append(L(x - 24, y2 - 32, x + 24, y2 - 32, ACCENT, 2.6))
        b.append(L(x, y2 - 32, x, y2 - 4, ACCENT, 1.5, dash="5 4"))
        b.append(T(x + 32, y2 - 30, "Cc", 13, fill=ACCENT, bold=True))

    b.append(L(490, y2 + 4, 490, y2 + 46, RED, 2))
    b.append(R(452, y2 + 46, 76, 24, WARM, RED, 1.8, 3))
    b.append(T(490, y2 + 63, "victim", 12, "middle", RED, bold=True))
    b.append(L(490, y2 + 70, 490, y2 + 106))
    b.append(L(452, y2 + 106, 528, y2 + 106, RED, 4.5))
    b.append(L(464, y2 + 118, 516, y2 + 118, RED, 4.5))
    b.append(T(542, y2 + 114, "a few tens of fC", 12, fill=GRAY))

    b.append(T(470, 62, "two long parallel conductors, a few tens of nm apart",
               15, "middle", DARK, bold=True))
    b.append(T(80, 380, "One wordline edge couples a sliver of charge into the "
                        "neighbour. One sliver is far too small to matter.",
               14, fill=DARK, bold=True))
    b.append(T(80, 406, "The return edge gives part of it back. Repeat a hundred "
                        "thousand times and the margin erodes.", 13, fill=GRAY))
    return wrap(w, h, "\n".join(b))


# ------------------------------------------------------------- fig-trapping
def fig_trapping():
    w, h = 940, 400
    b = []
    b.append(R(90, 258, 760, 84, "#eef2f7", MID, 1.6, 4))
    b.append(T(112, 306, "silicon substrate", 13, fill=GRAY))
    b.append(R(250, 210, 440, 48, "#dbe6f3", INK, 2, 4))
    # label sits below the trapped-electron dots, not among them
    b.append(T(470, 249, "gate oxide \u2014 a few nm of SiO\u2082", 13, "middle",
               INK, bold=True))
    b.append(R(250, 150, 440, 60, LIGHT, INK, 2, 4))
    b.append(T(470, 187, "gate \u2014 driven to VPP every activate", 13, "middle",
               INK, bold=True))
    b.append(R(300, 258, 340, 24, "#dcf0e2", GREEN, 1.6, 4))
    b.append(T(470, 275, "channel", 12, "middle", GREEN, bold=True))

    for x, y in [(306, 220), (356, 228), (416, 216), (470, 230),
                 (528, 218), (588, 226), (642, 218)]:
        b.append(C(x, y, 5, ACCENT))
    b.append(T(702, 208, "electrons trapped", 12, fill=ACCENT, bold=True))
    b.append(T(702, 226, "in the oxide", 12, fill=ACCENT))

    b.append(T(90, 78, "electrons trapped in the oxide shift Vth", 15,
               fill=ACCENT, bold=True))
    b.append(T(90, 102, "a shifted Vth means the transistor leaks more when it is "
                        "supposed to be off", 13, fill=DARK))

    # The consequences of the mechanism (cumulative, does not recover, distance 2)
    # are deliberately not here: they are the next slide's argument, and a figure
    # that answers the question before it is asked steals the discussion.
    b.append(T(90, 372, "This is the same hot-carrier damage that ages a "
                        "transistor for a decade, on a schedule.", 14, fill=DARK, bold=True))
    return wrap(w, h, "\n".join(b))


# ------------------------------------------------------------------ fig-trh
def fig_trh():
    w, h = 940, 420
    b = []
    x0 = 90
    b.append(L(x0, 300, 850, 300, INK, 2))
    b.append(L(x0, 300, x0, 90, INK, 2))
    b.append(T(x0 - 12, 94, "cells", 12, "end", GRAY))
    b.append(T(x0, 326, "few", 11, fill=GRAY))
    b.append(T(850, 322, "activations to flip", 12, "end", GRAY))

    import math
    pts = []
    for i in range(0, 101):
        x = x0 + 6 + i * 7.4
        m = i / 100.0
        val = math.exp(-((math.log(m + 0.05) + 1.15) ** 2) / 0.85)
        pts.append((x, 300 - val * 190))
    d = "M %.1f %.1f " % pts[0] + " ".join("L %.1f %.1f" % p for p in pts[1:])
    d += " L %.1f 300 L %.1f 300 Z" % (pts[-1][0], pts[0][0])
    b.append(P(d, COOL, INK, 2))

    tx = x0 + 30
    b.append(R(x0 + 2, 96, tx - (x0 + 2), 204, WARM, "none", 0, 0, op=0.6))
    b.append(L(tx, 96, tx, 300, RED, 2, dash="6 4"))
    b.append(T(x0 + 10, 126, "the weakest cell", 13, fill=RED, bold=True))
    for i, s in enumerate(["in the weakest module", "of one study, one node,",
                           "at one temperature"]):
        b.append(T(x0 + 10, 148 + i * 18, s, 12, fill=RED))

    b.append(T(600, 208, "most cells", 13, "middle", DARK, bold=True))
    b.append(T(600, 228, "need far more", 12, "middle", GRAY))
    b.append(T(830, 150, "the tail", 13, "end", ACCENT, bold=True))
    b.append(T(790, 170, "an attack lives here", 12, "end", ACCENT))

    b.append(T(90, 60, "the threshold is a distribution, and an attack targets the tail",
               15, fill=DARK, bold=True))
    b.append(T(90, 362, "\u201cour part needs 500,000\u201d describes the middle of "
                        "this curve.", 14, fill=DARK, bold=True))
    b.append(T(90, 386, "The attacker only needs one cell at the left end, and bigger "
                        "machines have more cells.", 13, fill=GRAY))
    return wrap(w, h, "\n".join(b))


# --------------------------------------------------------------- fig-rowpress
def fig_rowpress():
    w, h = 940, 410
    b = []
    b.append(T(70, 62, "hammering: many short activations", 14, fill=INK, bold=True))
    y = 116
    for i in range(0, 22):
        x = 70 + i * 34
        b.append(L(x, y - 26, x, y + 26, INK, 3))
    b.append(L(70, y, 820, y, MID, 1, dash="4 4"))
    b.append(T(70, y + 52, "each edge is a full destructive read and write-back", 12, fill=GRAY))

    b.append(T(70, 210, "RowPress: one long activation", 14, fill=RED, bold=True))
    b.append(R(70, 258, 740, 16, WARM, ACCENT, 1.6, 3))
    b.append(L(70, 288, 810, 288, MID, 1, dash="4 4"))
    b.append(T(440, 254, "the wordline stays high for milliseconds", 12, "middle",
               ACCENT, bold=True))
    b.append(T(70, 320, "the neighbours see a sustained field rather than a pulse, and "
                        "sustained does more damage per unit time", 13, fill=DARK))
    b.append(T(70, 356, "It does almost no activates \u2014 so anything that counts "
                        "activations is blind to it.", 14, fill=RED, bold=True))
    return wrap(w, h, "\n".join(b))


# ------------------------------------------------------------------- fig-pte
def fig_pte():
    w, h = 940, 400
    b = []
    x0, y = 70, 126
    b.append(R(x0, y, 44, 58, "#f1f4f8", MID, 1.6, 3))
    b.append(T(x0 + 22, 161, "N", 13, "middle", GRAY, bold=True))
    b.append(R(x0 + 44, y, 300, 58, LIGHT, INK, 1.6, 3))
    b.append(T(x0 + 194, 161, "PFN", 13, "middle", INK, bold=True))
    b.append(R(x0 + 344, y, 120, 58, COOL, MID, 1.6, 3))
    b.append(T(x0 + 404, y + 20, "flags", 12, "middle", GRAY))
    b.append(T(x0 + 344, y - 14, "12", 11, fill=GRAY))
    b.append(T(x0 + 464, y - 14, "0", 11, "end", fill=GRAY))
    b.append(T(x0 + 194, y + 78, "physical frame number", 12, "middle", GRAY))

    bx = x0 + 44 + 150
    b.append(R(bx - 9, y - 8, 18, 74, WARM2, RED, 2.2, 3))
    b.append(T(bx, y - 24, "one bit", 13, "middle", RED, bold=True))

    b.append(L(bx, y + 74, 262, 226, RED, 2, arrow=True))
    b.append(R(152, 232, 220, 58, WARM, RED, 1.6, 3))
    b.append(T(262, 258, "frame 0x1A3C0", 13, "middle", DARK, bold=True))
    b.append(T(262, 279, "your page, your data", 12, "middle", GRAY))
    b.append(R(470, 226, 220, 58, "#ffffff", INK, 1.6, 3))
    b.append(T(580, 252, "frame 0x1A3C1", 13, "middle", INK, bold=True))
    b.append(T(580, 273, "somebody else's", 12, "middle", GRAY))
    b.append(L(376, 261, 464, 261, RED, 2, arrow=True))

    b.append(T(70, 338, "The page table is ordinary memory. A flip in it moves a page.",
               14, fill=DARK, bold=True))
    b.append(T(70, 362, "No privilege check is bypassed: the MMU reads a table it "
                        "believes, and the table is wrong.", 13, fill=GRAY))
    return wrap(w, h, "\n".join(b))


# ---------------------------------------------------------------- fig-template
def fig_template():
    w, h = 940, 400
    b = []
    steps = [
        ("allocate", "a large block", 60, 190),
        ("hammer", "every candidate pair", 280, 210),
        ("scan", "all of it for a flip", 280 + 210 + 30, 190),
        ("template", "reuse that pair", 60, 190),
    ]
    # simple left-to-right chain, then a loop back
    xs = [60, 300, 540, 780]
    for i, (name, note, _x, _w) in enumerate(steps[:3] + [("template", "reuse that pair", 0, 0)]):
        x = xs[i]
        ww = 160
        b.append(R(x, 150, ww, 62, "#ffffff", INK, 1.6, 5))
        b.append(T(x + ww / 2, 176, name, 14, "middle", DARK, bold=True))
        b.append(T(x + ww / 2, 197, note, 11, "middle", GRAY))
        if i < 3:
            b.append(L(x + ww + 6, 181, x + 234, 181, MID, 1.8, arrow=True))

    b.append(P("M 860 146 C 860 96, 140 96, 140 146", "none", ACCENT, 1.8, dash="6 4"))
    b.append(T(500, 86, "one expensive search, then unlimited cheap attacks",
               13, "middle", ACCENT, bold=True))
    b.append(T(60, 268, "No timer. No physical addresses. No root.", 14, fill=DARK, bold=True))
    b.append(T(60, 294, "The search costs hours; the attack costs seconds.",
               13, fill=GRAY))
    return wrap(w, h, "\n".join(b))


FIGS = [
    ("fig-open-1.svg", lambda: fig_open(1)),
    ("fig-open-2.svg", lambda: fig_open(2)),
    ("fig-open-3.svg", lambda: fig_open(3)),
    ("fig-open-4.svg", lambda: fig_open(4)),
    ("fig-open-5.svg", lambda: fig_open(5)),
    ("fig-open-6.svg", lambda: fig_open(6)),
    ("fig-cell.svg", fig_cell),
    ("fig-row.svg", fig_row),
    ("fig-rowbuffer.svg", fig_rowbuffer),
    ("fig-hierarchy.svg", fig_hierarchy),
    ("fig-refresh.svg", fig_refresh),
    ("fig-refresh-flip.svg", fig_refresh_flip),
    ("fig-coupling.svg", fig_coupling),
    ("fig-trapping.svg", fig_trapping),
    ("fig-trh.svg", fig_trh),
    ("fig-rowpress.svg", fig_rowpress),
    ("fig-pte.svg", fig_pte),
    ("fig-template.svg", fig_template),
]

if __name__ == "__main__":
    for name, fn in FIGS:
        svg = fn()
        with open(os.path.join(OUT, name), "w") as f:
            f.write(svg)
        print("wrote %-20s %6d bytes" % (name, len(svg)))
