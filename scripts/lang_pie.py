"""Swap the 3D-contrib graph's language pie for a themed one.

github-profile-3d-contrib draws its pie from public-repo bytes only, which
misses most of the work (private and client repos), so the generated pie and
legend are removed and replaced with this curated breakdown. Keep LANGS in step
with assets/languages.svg.

The generated pie/legend is wrapped in <g transform="translate(40, <y>)">
(comma-separated), unlike the calendar/radar transforms, which use a space.
"""
import glob
import math
import re

LANGS = [  # (name, percent, colour)
    ("TypeScript", 36, "#ec7a4e"),
    ("Python", 26, "#f4a888"),
    ("PHP", 14, "#a4553a"),
    ("JavaScript", 12, "#c2663a"),
    ("SQL", 7, "#b0a699"),
    ("Other", 5, "#5a5048"),
]
BG = "#12100e"
CX, CY, R = 175, 640, 108          # pie, in the empty bottom-left of the 1280x850 graph
LEGEND_X, LEGEND_Y, ROW = 316, 566, 31
STEP = 1.4                         # seconds each language stays highlighted (loops forever)
POP = 9                            # how far the highlighted slice slides out, in px
FG, WEAK = "#f1ebe3", "#b0a699"


def strip_generated_pie(s):
    m = re.search(r'<g transform="translate\(40,\s*[\d.]+\)">', s)
    if not m:
        return s
    start, i, depth = m.start(), m.end(), 1
    while i < len(s) and depth > 0:
        ng, nc = s.find("<g", i), s.find("</g>", i)
        if nc == -1:
            break
        if ng != -1 and ng < nc:
            depth, i = depth + 1, ng + 2
        else:
            depth, i = depth - 1, nc + 4
    return s[:start] + s[i:]


def _text_hl(col):
    """Legend highlight colour: the slice colour, or a light tone if the slice is too dark to read."""
    r, g, b = (int(col[k:k + 2], 16) for k in (1, 3, 5))
    return col if (0.299 * r + 0.587 * g + 0.114 * b) > 110 else "#ffc39b"


def _highlight(i):
    """Timing shared by a slice and its legend row: out, hold, back, then wait for the others."""
    cycle = STEP * len(LANGS)
    f = STEP / cycle
    return (f'keyTimes="0;{f * 0.25:.3f};{f * 0.8:.3f};{f:.3f};1" dur="{cycle:g}s" '
            f'begin="{i * STEP:g}s" repeatCount="indefinite"')


def pie():
    total = sum(p for _, p, _ in LANGS)
    out = ['<g id="lang-pie">',
           f'<text x="{CX}" y="{CY - R - 22}" text-anchor="middle" class="fill-weak" '
           'style="font-size: 15px; letter-spacing: 2px;">LANGUAGES I WORK IN</text>']
    a0 = -math.pi / 2
    for i, (name, pct, col) in enumerate(LANGS):
        a1 = a0 + 2 * math.pi * pct / total
        x0, y0 = CX + R * math.cos(a0), CY + R * math.sin(a0)
        x1, y1 = CX + R * math.cos(a1), CY + R * math.sin(a1)
        large = 1 if a1 - a0 > math.pi else 0
        mid = (a0 + a1) / 2
        dx, dy = POP * math.cos(mid), POP * math.sin(mid)
        out.append(
            f'<path d="M{CX} {CY}L{x0:.2f} {y0:.2f}A{R} {R} 0 {large} 1 {x1:.2f} {y1:.2f}Z" '
            f'fill="{col}" stroke="{BG}" stroke-width="3" stroke-linejoin="round">'
            f'<title>{name} {pct}%</title>'
            f'<animateTransform attributeName="transform" type="translate" '
            f'values="0 0;{dx:.2f} {dy:.2f};{dx:.2f} {dy:.2f};0 0;0 0" {_highlight(i)}/></path>')
        a0 = a1
    for i, (name, pct, col) in enumerate(LANGS):
        y = LEGEND_Y + i * ROW
        out.append(f'<rect x="{LEGEND_X}" y="{y - 13}" width="15" height="15" rx="3" fill="{col}"/>')
        # fill as an attribute (not a class) so the animation can change it
        out.append(f'<text x="{LEGEND_X + 24}" y="{y}" fill="{FG}" style="font-size: 18px;">{name}'
                   f'<animate attributeName="fill" values="{FG};{_text_hl(col)};{_text_hl(col)};{FG};{FG}" {_highlight(i)}/></text>')
        out.append(f'<text x="{LEGEND_X + 200}" y="{y}" text-anchor="end" fill="{WEAK}" style="font-size: 18px;">{pct}%'
                   f'<animate attributeName="fill" values="{WEAK};{_text_hl(col)};{_text_hl(col)};{WEAK};{WEAK}" {_highlight(i)}/></text>')
    out.append("</g>")
    return "".join(out)


for p in glob.glob("profile-3d-contrib/*.svg"):
    s = open(p).read()
    s = strip_generated_pie(s)
    s = re.sub(r'<g id="lang-pie">.*?</g>(?=</svg>)', "", s, flags=re.S)  # idempotent
    s = s.replace("</svg>", pie() + "</svg>", 1) if s.rstrip().endswith("</svg>") else s
    open(p, "w").write(s)
    print("language pie written to", p)
