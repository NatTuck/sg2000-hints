# -*- coding: utf-8 -*-
"""Figures for the exam-2 review deck, Part I: the scheduler.

Thirteen diagrams, all concept-level: no addresses, no register names, no
vendor APIs. Generic names only — control, worker, logger, idle — and
sleep_until() / enter_critical() as stand-ins for whatever the kernel calls them.
"""
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)))

INK, DARK, LIGHT = "#1a4f8b", "#12365f", "#e8eef7"
MID, ACCENT, GREEN, RED, GRAY = "#7ea2c8", "#c2410c", "#15803d", "#b91c1c", "#6b7280"
FONT = "Lato, 'Helvetica Neue', Helvetica, Arial, sans-serif"

PAL = ["#dbe6f3", "#dcf0e2", "#f6dde7", "#f1ecd8"]
IDLE_FILL = "#f1f3f6"
WAIT_FILL = "#f7f8fa"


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
# 1 — the example: four tasks, one ladder
# =====================================================================
def fig_ladder():
    W, H = 1000, 400
    b = [txt(150, 44, "task", 15, "start", GRAY, bold=True),
         txt(500, 44, "priority", 15, "start", GRAY, bold=True),
         txt(650, 44, "wakes every", 15, "start", GRAY, bold=True),
         txt(860, 44, "work", 15, "start", GRAY, bold=True)]

    rows = [("control", "3", "10 ms", "1 ms", PAL[0]),
            ("worker", "2", "50 ms", "6 ms", "none"),
            ("logger", "1", "100 ms", "4 ms", "none"),
            ("idle", "0", "—", "—", IDLE_FILL)]

    y = 62
    for name, prio, period, work, fill in rows:
        b.append(rect(140, y, 300, 64, fill, INK, 2, rx=8))
        b.append(txt(162, y + 40, name, 20, "start", DARK, bold=True))
        b.append(txt(510, y + 40, prio, 20, "start", INK, bold=True))
        b.append(txt(650, y + 40, period, 18, "start", DARK))
        b.append(txt(860, y + 40, work, 18, "start", DARK))
        y += 78

    b.append(line(70, 330, 70, 70, MID, 3, arrow=True))
    b.append(txt(58, 352, "higher", 14, "start", GRAY, italic=True))
    b.append(txt(58, 370, "priority", 14, "start", GRAY, italic=True))
    save("fig-ladder.svg", W, H, b)


# =====================================================================
# 2..5 — the ready set, the waiting set, and the CPU
# =====================================================================
TASKS = [("control", "3", PAL[0]), ("worker", "2", "none"),
         ("logger", "1", "none"), ("idle", "0", IDLE_FILL)]
RY = [52, 114, 176, 238]
RC = [77, 139, 201, 263]


def sched_state(name, running, waiting, note=""):
    W, H = 940, 400
    b = [txt(60, 40, "ready", 16, "start", GRAY, bold=True)]
    wset = [w[0] for w in waiting]

    for i, (task, prio, fill) in enumerate(TASKS):
        y = RY[i]
        if i in wset:
            b.append(rect(60, y, 340, 50, "none", MID, 2, rx=8, dash="6 5", op=0.7))
            b.append(txt(80, y + 31, "sleep_until(t)", 15, "start", GRAY, italic=True, op=0.9))
        else:
            b.append(rect(60, y, 340, 50, fill, INK, 2, rx=8))
            b.append(txt(80, y + 32, task, 19, "start", DARK, bold=True))
            b.append(txt(384, y + 32, prio, 19, "end", INK, bold=True))

    b.append(rect(560, 40, 320, 240, "#ffffff", INK, 2.5, rx=10))
    b.append(txt(720, 70, "one core", 15, "middle", GRAY, bold=True))
    if running is None:
        b.append(txt(720, 168, "\u2014", 32, "middle", MID, bold=True))
        b.append(txt(720, 198, "nothing running", 15, "middle", GRAY, italic=True))
    else:
        b.append(txt(720, 158, TASKS[running][0], 30, "middle", DARK, bold=True))
        b.append(txt(720, 192, "priority " + TASKS[running][1], 15, "middle", GRAY))
        b.append(line(404, RC[running], 552, RC[running], INK, 3, arrow=True))

    b.append(txt(60, 322, "waiting", 16, "start", GRAY, bold=True))
    if not waiting:
        b.append(txt(60, 366, "empty", 15, "start", GRAY, italic=True))
    for k, (idx, label) in enumerate(waiting):
        x = 60 + k * 180
        b.append(rect(x, 336, 168, 52, "#ffffff", MID, 2, rx=8))
        b.append(txt(x + 14, 359, TASKS[idx][0], 16, "start", DARK, bold=True))
        b.append(txt(x + 14, 380, label, 13, "start", GRAY))

    if note:
        b.append(txt(560, 366, note, 16, "start", ACCENT, italic=True))
    save(name, W, H, b)


def fig_ready_setup():
    W, H = 940, 320
    b = [txt(60, 40, "ready", 16, "start", GRAY, bold=True)]
    for i, (task, prio, fill) in enumerate(TASKS[:3]):
        y = RY[i]
        b.append(rect(60, y, 340, 50, fill, INK, 2, rx=8))
        b.append(txt(80, y + 32, task, 19, "start", DARK, bold=True))
        b.append(txt(384, y + 32, prio, 19, "end", INK, bold=True))
    b.append(rect(560, 40, 320, 240, "#ffffff", INK, 2.5, rx=10))
    b.append(txt(720, 70, "one core", 15, "middle", GRAY, bold=True))
    b.append(txt(720, 168, "\u2014", 32, "middle", MID, bold=True))
    b.append(txt(720, 198, "not started", 15, "middle", GRAY, italic=True))
    save("fig-ready-setup.svg", W, H, b)


def fig_ready_first():
    sched_state("fig-ready-first.svg", 0, [])


def fig_ready_block():
    sched_state("fig-ready-block.svg", 1, [(0, "until t = 10")])


def fig_ready_next():
    sched_state("fig-ready-next.svg", 2, [(0, "until t = 10"), (1, "until t = 50")])


# =====================================================================
# 6, 7, 9 — the timeline
# =====================================================================
LANES = [("control", 3, 90), ("worker", 2, 160), ("logger", 1, 230), ("idle", 0, 300)]
SEGS = {0: [(0, 1), (10, 11)],
        1: [(1, 7)],
        2: [(7, 10), (11, 12)],
        3: [(12, 13)]}
X0, MS = 150, 70


def X(t):
    return X0 + t * MS


def timeline(name, mode):
    W, H = 1100, 430
    b = []

    b.append(line(X(0), 392, X(13), 392, GRAY, 2, arrow=True))
    for t in range(0, 14):
        b.append(line(X(t), 388, X(t), 396, GRAY, 2))
        b.append(txt(X(t), 416, str(t), 13, "middle", GRAY))
    b.append(txt(X(13) + 10, 384, "ms", 14, "start", GRAY, italic=True))

    for t in (0, 10):
        b.append(line(X(t), 66, X(t), 386, ACCENT, 1.6, dash="5 5", op=0.55))
    b.append(txt(X(0) + 6, 58, "tick", 14, "start", ACCENT, bold=True))
    b.append(txt(X(10) + 6, 58, "tick", 14, "start", ACCENT, bold=True))

    for i, (task, prio, y) in enumerate(LANES):
        b.append(txt(132, y + 26, task, 17, "end", DARK, bold=True))
        b.append(txt(132, y + 45, str(prio), 12, "end", GRAY))
        b.append(rect(X(0), y, X(13) - X(0), 38, "#fbfcfd", "#d7dee8", 1))
        for (a, c) in SEGS[i]:
            fill = IDLE_FILL if i == 3 else PAL[[0, 1, 2, 3][i]]
            b.append(rect(X(a), y, X(c) - X(a), 38, fill, INK, 1.6))

    if mode == "tick":
        b.append(txt(X(10) + 54, 58, "control becomes ready", 16, "start", ACCENT, bold=True))
    elif mode == "preempt":
        b.append(line(X(10) - 4, 168, X(10) - 4, 268, RED, 2.5, arrow=True))
        b.append(txt(X(10) - 16, 296, "control is ready, so it runs now", 17, "end", RED, bold=True))
        b.append(txt(X(10) + 10, 250, "cut here", 15, "start", RED, italic=True))
    elif mode == "resume":
        b.append(path(f"M {X(7)} 226 L {X(7)} 216 L {X(12)} 216 L {X(12)} 226", "none", GREEN, 2))
        b.append(txt((X(7) + X(12)) / 2, 208, "the same job, continued", 16, "middle", GREEN, bold=True))

    save(name, W, H, b)


def fig_timeline_tick():
    timeline("fig-timeline-tick.svg", "tick")


def fig_timeline_preempt():
    timeline("fig-timeline-preempt.svg", "preempt")


def fig_timeline_resume():
    timeline("fig-timeline-resume.svg", "resume")


# =====================================================================
# 8 — how a switch happens
# =====================================================================
def fig_switch():
    W, H = 1120, 210
    boxes = [("interrupt", "the timer fires"),
             ("save", "where it was\nand what it had"),
             ("pick", "the highest\npriority ready"),
             ("restore", "that task's\nsaved context"),
             ("return", "into that task,\nnot the old one")]
    bw, gap, y, bh = 200, 20, 60, 116
    b = []
    for k, (title, sub) in enumerate(boxes):
        x = 20 + k * (bw + gap)
        b.append(rect(x, y, bw, bh, PAL[0] if k == 0 else "#ffffff", INK, 2, rx=10))
        b.append(txt(x + bw / 2, y + 42, title, 19, "middle", DARK, bold=True))
        for j, s in enumerate(sub.split("\n")):
            b.append(txt(x + bw / 2, y + 70 + j * 20, s, 14, "middle", GRAY))
        if k < len(boxes) - 1:
            b.append(line(x + bw + 3, y + bh / 2, x + bw + gap - 3, y + bh / 2, INK, 2.5, arrow=True))
    save("fig-switch.svg", W, H, b)


# =====================================================================
# 10, 11 — the shared counter
# =====================================================================
def streams(name, atomic):
    W, H = 1000, 530
    b = []
    LX, CX, BW = 90, 560, 340

    b.append(txt(LX + BW / 2, 40, "logger  (priority 1)", 17, "middle", DARK, bold=True))
    b.append(txt(CX + BW / 2, 40, "control  (priority 3)", 17, "middle", DARK, bold=True))

    if not atomic:
        steps = [
            ("logger", "load  count", "count = 41", 70),
            ("control", "load  count", "count = 41", 138),
            ("control", "add   1", "42", 206),
            ("control", "store count", "count = 42", 274),
            ("logger", "add   1", "42", 342),
            ("logger", "store count", "count = 42", 410),
        ]
    else:
        steps = [
            ("logger", "load  count", "", 70),
            ("logger", "add   1", "", 138),
            ("logger", "store count", "count = 42", 206),
            ("control", "load  count", "count = 42", 300),
            ("control", "add   1", "43", 368),
            ("control", "store count", "count = 43", 436),
        ]

    # time runs down the page
    b.append(line(34, 76, 34, 470, GRAY, 2, arrow=True))
    b.append(txt(34, 62, "time", 14, "middle", GRAY, italic=True))

    for who, op, val, y in steps:
        x = LX if who == "logger" else CX
        fill = PAL[2] if who == "logger" else PAL[0]
        b.append(rect(x, y, BW, 46, fill, INK, 2, rx=8))
        b.append(txt(x + 18, y + 31, op, 18, "start", DARK))
        if val:
            b.append(txt(x + BW - 18, y + 31, val, 17, "end", INK, bold=True))

    if not atomic:
        b.append(txt(LX + BW + 24, 146, "preempted", 15, "start", RED, bold=True))
        b.append(txt(LX + BW + 24, 166, "here", 15, "start", RED, bold=True))
        b.append(line(LX + BW + 14, 128, LX + BW + 14, 148, RED, 2, arrow=True))
        b.append(txt(90, 512, "both stored 42.  one increment is gone.", 18, "start", RED, bold=True))
    else:
        b.append(rect(LX - 12, 58, BW + 24, 206, "none", GREEN, 2.5, rx=12, dash="7 5"))
        b.append(txt(LX + BW / 2, 292, "atomic", 16, "middle", GREEN, bold=True))
        b.append(txt(90, 512, "nothing can interleave.  count = 43.", 18, "start", GREEN, bold=True))

    save(name, W, H, b)


def fig_race():
    streams("fig-race.svg", False)


def fig_critical():
    streams("fig-critical.svg", True)


# =====================================================================
# 12 — deferred, not dropped
# =====================================================================
def fig_deferred():
    W, H = 1000, 380
    b = []
    yI, yC = 110, 250
    x0, x1, x2, x3 = 120, 340, 620, 800

    b.append(txt(104, yI + 26, "interrupt", 16, "end", DARK, bold=True))
    b.append(txt(104, yC + 26, "CPU", 16, "end", DARK, bold=True))

    # the request: arrives, then waits
    b.append(rect(x1, yI, x2 - x1, 40, "#fbe0d3", ACCENT, 2, rx=4))
    b.append(txt((x1 + x2) / 2, yI + 26, "pending", 16, "middle", DARK, bold=True))
    b.append(line(x1, yI - 20, x1, yI - 3, ACCENT, 2.5, arrow=True))
    b.append(txt(x1, yI - 30, "interrupt arrives", 15, "middle", ACCENT, bold=True))

    # the CPU: masked, then the handler
    b.append(rect(x0, yC, x2 - x0, 40, "#fbe4e4", RED, 2, rx=4))
    b.append(txt((x0 + x2) / 2, yC + 26, "interrupts masked", 16, "middle", RED, bold=True))
    b.append(rect(x2, yC, x3 - x2, 40, PAL[0], INK, 2, rx=4))
    b.append(txt((x2 + x3) / 2, yC + 26, "handler", 16, "middle", DARK, bold=True))

    # the unmask edge, where the request is taken
    b.append(line(x2, 56, x2, yC + 62, GRAY, 1.6, dash="5 5"))
    b.append(txt(x2 + 10, 70, "unmasked here", 15, "start", GRAY, bold=True))
    b.append(line(x2, yI + 46, x2, yC - 6, ACCENT, 2.5, arrow=True))

    b.append(txt(60, 352, "late, never lost", 18, "start", DARK, bold=True))
    save("fig-deferred.svg", W, H, b)


# =====================================================================
# 13 — why it must be short
# =====================================================================
def fig_short():
    W, H = 1020, 440
    b = []

    b.append(txt(60, 46, "the cost is latency", 17, "start", DARK, bold=True))
    b.append(rect(60, 74, 260, 46, "#fbe4e4", RED, 2, rx=6))
    b.append(txt(190, 103, "critical section", 16, "middle", RED, bold=True))
    b.append(line(330, 97, 400, 97, RED, 2.5, arrow=True))
    b.append(rect(410, 74, 300, 46, "#ffffff", MID, 2, rx=6))
    b.append(txt(560, 103, "worst-case interrupt latency", 15, "middle", DARK))

    b.append(txt(60, 226, "and the count is lost", 17, "start", DARK, bold=True))
    b.append(rect(60, 248, 340, 44, "#fbe4e4", RED, 2))
    b.append(txt(230, 276, "one masked window", 16, "middle", RED, bold=True))
    for x in (130, 300):
        b.append(line(x, 314, x, 296, ACCENT, 2.5, arrow=True))
        b.append(txt(x, 334, "event", 13, "middle", ACCENT))
    b.append(rect(470, 268, 210, 56, "#ffffff", ACCENT, 2, rx=8))
    b.append(txt(575, 292, "pending", 16, "middle", DARK, bold=True))
    b.append(txt(575, 312, "one flag, not two", 13, "middle", GRAY))
    b.append(path("M 402 284 C 430 284, 440 296, 466 296", "none", ACCENT, 2, arrow=True))

    save("fig-short.svg", W, H, b)


if __name__ == "__main__":
    fig_ladder()
    fig_ready_setup()
    fig_ready_first()
    fig_ready_block()
    fig_ready_next()
    fig_timeline_tick()
    fig_timeline_preempt()
    fig_switch()
    fig_timeline_resume()
    fig_race()
    fig_critical()
    fig_deferred()
    fig_short()
