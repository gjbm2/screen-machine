import sys
from pathlib import Path
p=Path(sys.argv[1]); s=p.read_text()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a); s=s.replace(a,b)
i=s.index('"""Visitors'); j=s.index("from __future__")
s='''"""Visitors: a shoal, a shark or a pair of rays that comes in from out of sight, crosses the tank and leaves.

A Route is a curve through open water, new every time. In a shoal only the informed few steer for it all the time (Couzin
2005); the rest keep company by the school rule (school.py) and look to the route when they have strayed. On the way a shoal
may stop: to mill, to feed in a loose cloud, to graze the rock. ``Hunt`` is a visit of two shoals, one after the other.
"""
'''+s[j:]
i=s.index("STEP = 0.1"); j=s.index("class Route:")
s=s[:i]+'''STEP = 0.1                  # metres between a route's points
DECIDE = 4 / 60             # seconds between a shoaling animal's decisions (school.py)
LEADERS = 0.18              # of a shoal
SLIDE_S = 3.0               # how long a shoal takes to change its mood

# depth: metres behind the glass; clear: metres from rock; tube: half width and height of the shoal; look: metres ahead;
# pause: what they may stop for (MOODS), how often, for how many seconds
KINDS = {
    "fusiliers": dict(species="fusilier", depth=(3.8, 8.0), height=(0.1, 1.9), clear=0.55, tube=(0.85, 0.42), length=3.6,
                      look=1.5, size=(55, 90), pause=("feed", 0.35, (20, 45))),
    "trevally": dict(species="trevally", depth=(4.8, 8.5), height=(0.4, 1.7), clear=0.8, tube=(0.90, 0.42), length=3.2, look=1.3,
                     size=(18, 26), pause=("mill", 1.0, (25, 60))),
    "hunt": dict(species="trevally", depth=(4.8, 8.5), height=(0.4, 1.7), clear=0.8, tube=(0.60, 0.35), length=2.4, look=1.3,
                 size=(8, 12)),
    "shark": dict(species="reef_shark", depth=(3.2, 8.5), height=(-0.1, 1.2), clear=0.62, tube=(0, 0), length=0, look=1.9,
                  size=(1, 1), over_crest=0.65),
    "eagle_ray": dict(species="eagle_ray", depth=(3.6, 8.0), height=(0.2, 1.35), clear=0.75, tube=(0.75, 0.25), length=1.8,
                      look=1.8, size=(1, 2)),
    "surgeonfish": dict(species="surgeonfish", depth=(3.0, 7.5), height=(0.1, 1.1), clear=0.3, tube=(0.40, 0.22), length=2.2,
                        look=0.8, size=(15, 22), pause=("graze", 1.0, (22, 42))),
}
# a shoal that has stopped: the two dials (Filella 2018's cloud and mill), the pull round the middle, metres about the spot
MOODS = {"mill": dict(noise=0.3, align=1.5, guide=0.6, room=1.6), "feed": dict(noise=0.7, align=1.0, guide=0.0, room=1.1),
         "circle": dict(noise=0.3, align=1.5, guide=2.0, room=2.4), "graze": {}}


'''+s[j:]
r("def plan(rng, kind: str, terrain, windows, size_m: float) -> Route | None:\n    \"\"\"A new way through the tank, both ends out of sight; None if this draw would touch something.\"\"\"\n",
"def plan(rng, kind: str, terrain, windows, size_m: float, mood: str | None = None, spot=None) -> Route | None:\n    \"\"\"A new way through the tank, both ends out of sight, by a place to stop at if the shoal has a ``mood`` to (at ``spot``, if\n    given). None if this draw would touch something.\"\"\"\n")
r('''    if k.get("stop"):                                       # graze somewhere on the way''','''    if mood == "graze":                                     # somewhere on the way''')
a=s.index('    elif k.get("wheel"):'); b=s.index("    else:\n        mids = [np.array([side * span")
s=s[:a]+'''    elif mood:                                              # in the open, with room to turn
        stop_at = spot if spot is not None else open_water(rng, k, terrain, windows, MOODS[mood]["room"])
        if stop_at is None:
            return None
        mids = [stop_at]
'''+s[b:]
i=s.index("class Pass:")
s=s[:i]
p.write_text(s)
