"""The way round: clear of rock, under the surface, through the place asked for, and the same each time."""
import numpy as np

from aquarium.service.world import way
from aquarium.service.world.terrain import Terrain

LEFT, RIGHT = [-9.0, 1.0, -5.0], [9.0, 1.0, -5.0]


def wall(gap: bool) -> Terrain:
    """Open water, and across it at x = 0 a wall higher than the water; with a gap in it 2 m wide, 7 to 9 m behind the glass."""
    x, _, z = np.meshgrid(np.arange(-10, 10.01, 0.25), np.arange(-1.2, 3.01, 0.25), np.arange(-14, 0.01, 0.25), indexing="ij")
    d = np.abs(x) - 0.4
    if gap:
        d = np.maximum(d, 1.0 - np.abs(z + 8))
    return Terrain(d, [-10, -1.2, -14], 0.25, [], 2.0)


def test_it_finds_the_gap_and_keeps_clear():
    reef = wall(True)
    points, kept = way.now(way.way(reef, LEFT, RIGHT, 0.5, 1.5, -1.0))
    assert kept > 0.42 and reef.distance(points).min() > 0.42
    assert points[:, 1].max() <= 1.5 and points[:, 2].max() <= -1.0
    assert np.allclose(points[0], LEFT) and np.allclose(points[-1], RIGHT)
    assert np.linalg.norm(np.diff(points, axis=0), axis=1).max() < 0.35
    assert -9 < points[np.argmin(np.abs(points[:, 0])), 2] < -7
    again, _ = way.now(way.way(reef, LEFT, RIGHT, 0.5, 1.5, -1.0))
    assert (again == points).all()


def test_a_tight_gap_gives_what_there_is_and_a_wall_nothing():
    _, kept = way.now(way.way(wall(True), LEFT, RIGHT, 1.2, 1.5, -1.0))
    assert 0.6 < kept < 1.0
    assert way.now(way.way(wall(False), LEFT, RIGHT, 0.5, 1.5, -1.0)) is None


def test_it_goes_by_the_place_asked_for():
    points, _ = way.now(way.way(wall(True), LEFT, RIGHT, 0.4, 1.5, -1.0, via=[-3.0, 0.5, -3.0]))
    assert np.linalg.norm(points - [-3.0, 0.5, -3.0], axis=1).min() < 0.3


def test_it_works_in_small_portions():
    assert sum(1 for _ in way.way(wall(True), LEFT, RIGHT, 0.5, 1.5, -1.0)) > 20
    way.ready()
