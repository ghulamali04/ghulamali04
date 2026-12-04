# Removes the language pie + legend group from the generated 3D-contrib SVG.
# The pie/legend is wrapped in <g transform="translate(40, <y>)"> (comma-separated),
# which is distinct from the calendar/radar transforms that use a space.
import re, sys, glob
paths = glob.glob("profile-3d-contrib/*.svg")
for p in paths:
    s = open(p).read()
    m = re.search(r'<g transform="translate\(40,\s*[\d.]+\)">', s)
    if not m:
        print("no pie group in", p); continue
    start = m.start(); i = m.end(); depth = 1
    while i < len(s) and depth > 0:
        ng = s.find('<g', i); nc = s.find('</g>', i)
        if nc == -1: break
        if ng != -1 and ng < nc:
            depth += 1; i = ng + 2
        else:
            depth -= 1; i = nc + 4
    open(p, "w").write(s[:start] + s[i:])
    print("pie removed from", p)
