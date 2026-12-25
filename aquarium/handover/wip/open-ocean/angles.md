# The open ocean from two sides, 90 degrees apart (owner, 25 Dec)

Copy of the tree with all changes: `/tmp/claude-1000/s/881950641706/scratchpad/ocean-angles/tree` (base 43ed5675a); the base beside it in `base_aquarium`. Left as it was at 00:22.

- **Windows, done and tested:** `around: {at, turn}` in `views.py`, `config.py`, `__main__.py`, `panes.py` (films and counts take the service's windows from there). `test_views.py` and `test_exhibits.py` have new tests. Every scene's windows in the three deployments: the same bytes as before (45 cases).
- **For the first live change, the record only:** `around: {at: [0, 0, -6], turn: 90}`, `eye_strength: 0`. The school's water box stays `[-3.7, 3.7, -9.0, -3.0]`: its middle is `at`, and both glasses stand outside it, 1.3 m beyond its corners.
- **To wait, written but hardly run (2 s of world, no error):** a cabin behind each glass that fish and sharks swim round (`open_ocean.py: cabins`, `open_ocean_school.py: _off`, `open_ocean_sharks.py`), in place of the wall at z = 0. No test run, no cost read, no check that nobody goes through a glass.
  If it is taken, `test_scenes.py`'s row for the open ocean must say `moves_with_windows=True`. It is needed before the windows come nearer: at 4.5 m they stand in the corners of the school's water.
- **Not seen in Unreal:** no still was drawn. Worked out from the source: the sea's fan and the water's volume cover both windows at 45 degrees; the drifting specks lie in a box made for the old windows, so they will be a patch some metres off. `aq_open_ocean_angles.py` (new, never run) draws such stills in a trial level of its own.
- Not counted: how much of the school each screen holds; the sharks; layout (b); one screen or three beyond the tests.

## Nobody through the glass (25 Dec, after the owner saw a shark come through a screen)

- **Files, handed to the coordinator, not live when this was written:** `/tmp/claude-1000/s/881950641706/scratchpad/ocean-glass/hand/` (`open_ocean.py`, `open_ocean_school.py`, `open_ocean_sharks.py`, `test_open_ocean_school.py`). `test_scenes.py`'s row for the open ocean drops `moves_with_windows=False`. This replaces the "to wait" item above.
- **How:** the space from each glass to 1.2 m behind it, where the eye is, is a solid body to all who swim: `cabins(views)`, from whatever windows the service hands over. Sharks weigh it when they choose a turn (never within .55 m, rather not within .85 m, of their way) and their real skin is pressed clear of it as of another shark. Fish go round it from .45 m; one that still meets it slides along it and is counted (`touches: cabin`).
- **Checks:** `glass.py` beside `hand/`: `run SEED MINUTES` and `course N` (sharks started on a way through the glass), run from `old/` or `new/`; `tally.py` puts them side by side.
