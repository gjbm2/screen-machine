# The mantas swim by their own wings: where it stands (24 Dec, 04:30)

Nothing here is wired into the world or Unreal yet. Nothing is committed.

## What exists

- `aquarium/tools/bigtank_manta_swim.py`: `Wings` (the drawn stroke cut into lifting plates on the swim core), `WingMotor` (steering), `alone()` (one or more mantas in open water).
- `aquarium/tools/bigtank_manta.py` `stroke()`: two new arguments, `pitch_trim` and `roll_trim` (radians of steady twist at three quarters of the span). At zero the stroke is exactly the old one, and the live shader still matches it (`bigtank_move_check`: typical 0.027 mm, worst 0.41 mm).
- `bigtank_manta_move.hlsl` in this folder: the live move shader plus the two twists as inputs `PitchTrim` and `RollTrim`. Checked against `stroke()` with the twists on: typical 0.028 mm, worst 0.71 mm on a 3 m manta (`checks/shadercheck.py <this folder>`). It is NOT in `aquarium/unreal/Shaders/` because it needs two new inputs declared in `manta()` in `aq_bigtank.py`.
- `checks/`: the scripts behind every number below. Run each as `aquarium/tools/bigtank_cpu.sh --sim python -u aquarium/handover/wip/manta-swim/checks/<name>.py`.

## To wire it in

1. World: per step `motor.sense(swim, who, dt); motor.act(dt); push = zeros((E, 3)); wings.loads(swim, who, dt, push, water); swim.step(dt, push=push)`. Position and attitude are `swim.X`, `swim.R`.
2. Record: the stroke's arguments are `wings.phase`, `.left`, `.right`, `.held`, `.pitch_trim`, `.roll_trim`. Today's record carries phase, amp, bend and held; `left = amp + .3 bend`, `right = amp - .3 bend`, so bend = (left - right) / .6, which now reaches 1.33 (it was held to 1). The two twists need two channels: `pitch_trim` is within +-0.45, `roll_trim` within +-0.3.
3. Shader: copy this folder's `bigtank_manta_move.hlsl` over the live one and declare `PitchTrim` and `RollTrim` in `manta()`; add the two arguments to the `vertex(...)` line and the `now` line in `bigtank_move_check.py` (as `checks/shadercheck.py` has them).
4. The hand-written body pitch and heave in `bigtank_behave.py` go: the body now nods and heaves by itself.

## What the checks found

- The drawn stroke swims, as drawn. No constant of it was changed.
- Lift must be put on at the middle of each plate's chord (the module's header says why). At the quarter chord a glide pitched itself apart.
- A beating wing keeps about 0.6 of its steady lift (`wake()`); without that the manta was 30% too fast.
- `DRAG` 0.020 puts the speed on the measured line at 0.6 lengths a second. `HEAVY` (weight in water, 2%) and `SIDE` are guesses.
- One wing sweeping wider turns the animal AWAY from that wing, about 0.75 rad/s for each unit of `lean`, and banks it into the turn (`checks/gain.py`). A step change of sweep throws the body sideways: every control is slewed.
- Twisting the wings against each other rolls it for a moment only, and yaws it the wrong way. The slide sideways that follows undoes the roll.
- A stronger pitch reflex than 1.6 makes the nod worse, not better (`checks/nod.py`).

## What is left

- A steep bank (30 to 80 degrees, belly to the glass) and a loop: the body cannot do either. See the report's last section for the likely routes.
- The nod (about +-7 degrees) and the speed's swing in a beat (about +-23%) look large. The mass is 119 kg from the drawn volume for a 3.0 m span; a real one of that span is probably heavier.
- Below about 0.5 m/s it wallows.
- Head fins and tail carry no force. No current has been tried (`loads(..., water=)` takes one).
