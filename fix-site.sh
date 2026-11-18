#!/usr/bin/env bash
# Fix the site: kill the per-deck reference companions, and wire in the
# Picking a Board deck so it shows up in the navbar and on the home page.
#
# Every edit asserts on an exact match count, so it cannot silently half-apply.
# Safe to re-run: it skips anything already done.
set -euo pipefail

cd "$(dirname "$0")"   # repo root: sg2000-hints/
echo "root: $PWD"
echo

python3 - <<'PY'
import pathlib, sys

root = pathlib.Path('.')
errors = []

# ------------------------------------------------- 1. delete the refs decks
decks = ['boot', 'freertos', 'oz64-image', 'i2c', 'memory', 'power', 'gpu', 'npu']
for d in decks:
    p = root / f'{d}-slides' / 'refs.md'
    if p.exists():
        p.unlink()
        print('deleted ', p)

# --------------------------------------------- 2. drop whole-line refs links
for fname, expect in (('_quarto.yml', 8), ('index.qmd', 8)):
    p = root / fname
    lines = p.read_text().splitlines(keepends=True)
    kept = [l for l in lines if 'refs.md' not in l]
    dropped = len(lines) - len(kept)
    if dropped == 0:
        print('skip     ', fname, '(already clean)')
    elif dropped != expect:
        errors.append(f'{fname}: dropped {dropped} lines, expected {expect}')
    else:
        p.write_text(''.join(kept))
        print('edited   ', fname, f'-{dropped} lines')

# ------------------------------------------------------- 3. reword mentions
edits = [
    ('power-slides/index.qmd', '## Refs', '## Where to Go Next'),
    ('power-slides/index.qmd',
     'See [Reference Notes](refs.md) for the condensed version, and:',
     'See also:'),
    ('gpu-slides/index.qmd', '- [Reference Notes](refs.md) \u00b7 ', '- '),
    ('npu-slides/index.qmd', '- [Reference Notes](refs.md) \u00b7 ', '- '),
    ('freertos-slides/index.qmd',
     'you have? Reference refs.md for sources and next reading.',
     'you have?'),
    ('i2c-slides/index.qmd',
     'refs.md and the `examples/` tree for the full code.',
     'the `examples/` tree for the full code.'),
    ('memory-slides/index.qmd',
     'Point them at `refs.md` for the condensed version with the full numbers and the\n'
     'per-claim sources.',
     'The per-claim sources are in these notes, under each number.'),
]
for fname, old, new in edits:
    p = root / fname
    s = p.read_text()
    n = s.count(old)
    if n == 0:
        print('skip     ', fname, '(already clean)')
    elif n != 1:
        errors.append(f'{fname}: matched {n} times: {old[:50]!r}')
    else:
        p.write_text(s.replace(old, new))
        print('reworded ', fname)

# ------------------------------------------- 4. navbar entry for the new deck
NAV = """      - text: Picking a Board
        menu:
          - picking-a-board/index.qmd
"""
p = root / '_quarto.yml'
s = p.read_text()
if 'picking-a-board' in s:
    print('skip      _quarto.yml (entry already present)')
else:
    anchor = '  search: true'
    if s.count(anchor) != 1:
        errors.append(f'_quarto.yml: anchor {anchor!r} matched {s.count(anchor)} times')
    else:
        p.write_text(s.replace(anchor, NAV + anchor))
        print('wired     _quarto.yml (+ navbar entry)')

# --------------------------------------- 5. home-page section for the new deck
HOME = """
## Picking a Board

- [Picking a Board](picking-a-board/index.qmd) — from a dime to a datacenter: what a
  price buys, why a dev board is advertising, and why the Pi costs $200.
"""
p = root / 'index.qmd'
s = p.read_text()
if 'picking-a-board' in s:
    print('skip      index.qmd (section already present)')
else:
    if not s.endswith('\n'):
        s += '\n'
    p.write_text(s + HOME)
    print('wired     index.qmd (+ home-page section)')

# --------------------------------------------------------------- 6. verify
bad = []
for p in root.rglob('*'):
    if p.is_file() and p.suffix in {'.md', '.qmd', '.yml'} and '_site' not in p.parts:
        try:
            t = p.read_text()
        except (UnicodeDecodeError, OSError):
            continue
        if 'refs.md' in t and p.name != 'i2c-journal.md':
            bad.append(f'dangling refs.md mention: {p}')

for d in decks:
    if (root / f'{d}-slides' / 'refs.md').exists():
        bad.append(f'{d}-slides/refs.md STILL EXISTS')

nav = (root / '_quarto.yml').read_text()
if 'picking-a-board/index.qmd' not in nav:
    bad.append('_quarto.yml: Picking a Board not in navbar')
if 'picking-a-board/index.qmd' not in (root / 'index.qmd').read_text():
    bad.append('index.qmd: Picking a Board not linked')

if errors or bad:
    print('\nPROBLEMS:')
    for x in errors + bad:
        print('  ', x)
    sys.exit(1)

print('\nok - refs decks gone, no dangling references, deck wired into the site')
PY

echo
echo "Next:  git add -A && git status"
echo "Then:  quarto render        (clears the stale _site/*/refs.html)"
