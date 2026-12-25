"""Every animal's place and attitude at every step, as one number each: run it on the committed files and through mine.py and compare.
Usage: bits.py seconds seed scene.json propel   (propel "" = as the scene file says)"""
import hashlib, sys, numpy as np
from pathlib import Path
from aquarium.service.world import bigtank as B
from aquarium.tools import bigtank_ahead as A_
T, seed, scene, propel = float(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3]), sys.argv[4] if len(sys.argv) > 4 else ""
w = B.World(None, seed, scene=scene, **({"propel": propel} if propel else {})); h = [hashlib.sha256() for _ in w.animals]; f = hashlib.sha256(); n = 0
for n in range(int(T * 60)):
    w.step()
    for q, a in zip(h, w.animals): q.update(np.asarray(a.pos, float).tobytes() + np.asarray(a.A, float).tobytes())
    if n % 60 == 0: f.update(w.message(n, w.t))                                 # and the whole message, small fish and all, once a second
print("steady" in A_._weigh.py_func.__code__.co_varnames, "|", n + 1, "steps of", len(w.animals), "animals")
for s, q, a in zip(w.kind, h, w.animals): print("%-10s %-14s %s %s" % (s["name"], type(a).__name__, q.hexdigest()[:24], np.round(a.pos, 5).tolist()))
print("the wire messages", f.hexdigest()[:24])
