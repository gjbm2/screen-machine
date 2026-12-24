"""The least a scene's world and cast can be: for tests that run the world's own process (world/runner.py)."""
import numpy as np

from aquarium.service import protocol as P


class Cast:
    n = 0

    def __init__(self, seed): ...
    def roster(self): return np.zeros(0, P.ROST)
    def control_list(self): return []


class World:
    def __init__(self, scene_dir, seed, views=None, night=0.0): ...
    def step(self): ...
    def message(self, seq, time, epoch=1): return P.pack_state([], (0.0,) * 8, seq=seq, time=time, epoch=epoch)
    def event(self, name): ...
    def set_night(self, night): ...
    def report(self): return {}
