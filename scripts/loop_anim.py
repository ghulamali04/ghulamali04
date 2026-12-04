"""Make the 3D-contrib graph animate continuously.

github-profile-3d-contrib plays its "growing" animation once (dur 3s,
repeatCount 1). This rewrites those animations to loop forever:
- bars rise, hold and settle in a wave that sweeps across the year,
- the radar polygon breathes on the same cycle.
Runs after the generator in CI. Safe to run twice: only one-shot 3s animations are touched.
"""
import glob
import re

CYCLE = 8.0        # seconds per loop
WAVE = 2.6         # seconds for the wave to cross from the first week to the last
WIDTH = 1280.0
KEYS = 'keyTimes="0;0.38;0.8;1" calcMode="spline" keySplines="0.45 0 0.2 1;0 0 1 1;0.45 0 0.55 1"'

ONE_SHOT = re.compile(r'<(animate|animateTransform)\b([^>]*?)values="([^";]*);([^"]*)"([^>]*?)dur="3s" repeatCount="1"')


def loop(match, begin):
    tag, pre, a, b, post = match.groups()
    return (f'<{tag}{pre}values="{a};{b};{b};{a}"{post}dur="{CYCLE:g}s" {KEYS} '
            f'begin="{begin:.2f}s" repeatCount="indefinite"')


def process(s):
    out, pos, begin = [], 0, -0.0
    for m in ONE_SHOT.finditer(s):
        out.append(s[pos:m.start()])
        if m.group(1) == "animateTransform":
            # A new bar: its x (first number of the translate) sets its place in the wave.
            x = float(m.group(3).split()[0])
            delay = WAVE * x / WIDTH
            begin = -((CYCLE - delay) % CYCLE)  # negative begin = already running at load
        elif 'attributeName="points"' in m.group(0):
            begin = 0.0                          # radar
        out.append(loop(m, begin))               # bar heights reuse their bar's begin
        pos = m.end()
    out.append(s[pos:])
    return "".join(out)


for p in glob.glob("profile-3d-contrib/*.svg"):
    s = open(p).read()
    new = process(s)
    open(p, "w").write(new)
    print(f"looped {len(ONE_SHOT.findall(s))} animations in {p}")
