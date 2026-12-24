"""tiny_world with settings of its own, and a report of what it was told (test_service.py)."""
from aquarium.service.tests.tiny_world import Cast, World as Tiny       # noqa: F401 (the runner loads both)


class World(Tiny):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.got: dict = {}

    def setting(self, name, value):
        self.got[name] = float(value) if name == "tank_size" else int(value)

    def report(self):
        return {**super().report(), "got": self.got}
