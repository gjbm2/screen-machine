"""The living part of the aquarium: where every animal is and what it is doing, 60 times a second.

runner.py is what the service uses; the rest runs in its child process.
"""
# what WorldRunner.event() and the service's /api/v1/event accept
EVENTS = ("shark", "eagle_ray", "trevally", "fusiliers", "big_school", "near_school", "surgeonfish", "cleaning", "startle", "boat")
