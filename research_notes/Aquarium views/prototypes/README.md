# Prototypes behind the view notes

Quick proofs from the research of 23 Dec 2026, kept because a note leans on them. None is production code. Run each in a folder of its own: they write
pictures where they are run. `aq` = `~/.venvs/sm-aquarium/bin/python`, `bpy` = `~/.venvs/sm-aquarium-bpy/bin/python`.

| File | What it is | Run with |
|---|---|---|
| `penguin/penguin_bpy.py` | A Humboldt penguin from curves only: `OUT.png [view] [flipper angle]`. `penguin.jpg` is its best so far | bpy |
| `penguin/mocap.py` | Reads the measured swimming data. Put [Zenodo 7439667](https://zenodo.org/records/7439667)'s files in `mocap/` first | needs openpyxl |
| `penguin/window_dome.py`, `window_dome_sizes.py` | The recommended window traced in 3D: moved eye, lookup table, bird sizes | aq |
| `penguin/dome_check.py`, `pool_light.py`, `birds_in_view.py` | Independent check of the dome; light patterns on a shallow floor; how often a bird is in view | aq |
| `school-and-kelp/school.py`, `view.py` | The school solver (3,000 to 5,000 fish) and a crude picture of it, `school.jpg` | needs numba; `view.py` also ffmpeg |
| `school-and-kelp/kelp.py` | Kelp fronds bending in a swell | needs numba |
| `cichlid/mbuna.py` | Four cichlid liveries through our own fish builder; `mbuna.jpg` | aq |
| `jelly/nettle_bpy.py` | A generated sea nettle, one frame; `nettle.jpg` | bpy |
| `jelly/dftl.py`, `band.py` | Cost of trailing strands; banding on dark blue after the video encode (ffmpeg) | aq |
| `jelly/cyl.py`, `cylpic.py` | What a round tank does to the picture, against a flat one | aq |
| `fins/fin_strip.py` | A goldfish tail as a trailing strip. Slow: over a minute | aq |
| `optics/` | True refraction against the moved eye (`snell166.py`); 8-bit video steps on dark blues (the other three; ffmpeg) | aq |
| `deep-sea/lamp.py`, `lamp2.py` | Lamplight scattering in murky water, seen from the sphere | aq |
| `big-tank/` | Hall and tunnel sizes, tunnel refraction, composition sketches | aq |

Run after being moved here: the four dome and pool scripts, `cichlid/mbuna.py`, `jelly/cyl.py`, `deep-sea/lamp2.py`, `big-tank/geo.py`, `optics/snell166.py`. The rest were
only checked for syntax, and `fins/fin_strip.py` was stopped at 55 seconds.
