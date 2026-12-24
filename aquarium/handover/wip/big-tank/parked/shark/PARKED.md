# Sharks, parked 24 Dec about 19:25 (PC restart)

The scratchpad may be gone after the restart: everything needed is here. Nothing is committed by the worker; the repo's live files and
`assets/big-tank` were not touched. No Unreal job of this work is queued. An Unreal job waits for the coordinator's word that the publish copy is done.

## Files here
- `tools/bigtank_shark.py`, `tools/bigtank_shark_skin.py`, `tools/bigtank_export_shark.py`: the new versions of the repo's files (based on 0cf2cf99e).
- `shaders/bigtank_shark_skin.hlsl`: the repo's file plus five lines, the sand tiger's uneven eye ring. The blacktip's eye is unchanged.
- `drawing/`: my drawing scripts (`mouth.py OUT kind`, `line2.py`, `look.py`, `sheet_mouth.py`, `sheet_side.py`, `side.py`, `checks.sh`, `pair.py`).
  They hold absolute scratchpad paths: change them. `*_before_r7.py` are the versions before the last round.
- `side-folder.txt`: what the side export folder held. Maps are not copied; they are made again by command 4.

## Done and seen
- Blacktip: paint line fixed (snout brown, tail clean), its three maps made and looked at. The repo's skin file still whitens its snout: make no
  blacktip maps from it. It still wants engine stills: side, above, 1 m, 5 m.
- Sand tiger: softer, wider fade into the belly; back less brown; upright nostril with flap. Seen in processor pictures.
- Side fins measured: only the pose, left alone.

## Written, compiles as Python, NOT drawn, tested or judged (the coordinator's last order)
- Mouth: toothed opening to end at .100 of the body (was about .13; measured in iNaturalist 234346103), closed crease to .117, pale fold under it.
- Eye: radius .0042 (was .0052), so the engine's eye is .10 of eye to snout tip (was about .12). Photographs: .09 (150646864), .10 (68481348),
  about .13 and blurred (234346103).
- Teeth: five crowded rows, crossing, front lower row leaning out; shortened, they were about twice too long.
- Gum: greyer, uneven; a wet mask (`bigtank_shark_skin.wet`) makes it smoother in the exporter's surf map.
- Not run: shader compile, swim tests, movement check, seam check.
- Limits: width from above and movement must stay (the owner accepted both).

## Next step
Draw the mouth, compare with iNaturalist 150646864 and 68481348, fix, then the checks, then mesh and maps into a side folder, then the sheet.

## Commands
Work in a copy, not the repo: `W=<scratchpad>/ov`, holding links to the repo's top level with real copies of `aquarium/tools` and `aquarium/service`;
put the three files from `tools/` in `$W/aquarium/tools/`. Then, in `$W`:
1. `PYTHONPATH=. aquarium/tools/builder_cpu.sh python <drawing>/mouth.py OUT.png sandtiger`
2. `BIGTANK_SHADERS=<folder of all the repo's shaders with this one over it> PYTHONPATH=. aquarium/tools/builder_cpu.sh python -m aquarium.tools.bigtank_shark_check compile`
3. `PYTHONPATH=. aquarium/tools/builder_cpu.sh python -m pytest -q -p no:cacheprovider aquarium/service/tests/test_swim.py`
4. `PYTHONPATH=. aquarium/tools/builder_cpu.sh python <drawing>/side.py sandtiger mesh maps` and the same with `blacktip maps` (set the folder in side.py)
5. `bigtank_shark_check move` and `seam`. seam reads `bigtank_export.OUT`, so point that at the side folder first.
After the coordinator's word: the files into the repo, exports into `assets/big-tank`, `spec` last, one Unreal job for both sharks
(`bring,materials --only sandtiger`, `--only blacktip`; `live`; stills; `live`), its id sent at once.
