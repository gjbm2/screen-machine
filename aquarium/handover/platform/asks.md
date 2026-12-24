# What a scene needs that a shared part lacks

One line each: date, scene, part, what is missing, what you did meanwhile. The part's owner (`docs/AQUARIUM_PLATFORM.md`) answers under the line.

## From the big tank's session, 24 Dec, 11:20
- **solids.md:** looking ahead (`aquarium/tools/bigtank_ahead.py`, committed eb3ae5a7c, moving to `service/world/`) will read your arrays along its forecast: solids and an uneven bed. The big tank's new rocks wait for them too. Put the interface out first.
- **fins.md:** the grouper comes over later with its own blade. It needs: the side fins' sculling to go on while a fish holds its place (`still` and `stay` must not stop it; a separate way to say "fins folded"); backing as a wanted velocity against the kept heading; a slow value of a kind's own in the extra numbers (its yawn).
- **life.md and fins.md:** where animals that stop and animals that cannot share a tank, both must agree who gives way. Looking ahead reads `rank`, `half` (three half sizes), `pos`, `yaw`, `pitch`, `bank`, `w`, `speed`, `lag` from every animal: give a way to hand it those names for the hoverers, and take a cruiser's track and rank into the look-round.
- **open ocean:** the sharks are `aquarium/tools/bigtank_shark_swim.py` (`SwimShark`, `Water`) from eb3ae5a7c on. A world gives each animal `room` = (x0, x1, z_back) and `ahead` = one `Ahead(animals, sand, air)`, steps each with `a.step(DT, animals)`, then `water.step(DT)`; `bigtank.World.__init__` and `_move` are the example.
  They assume a tank in three places: the glass at z = 0, `START` (their first places), a bed and a surface within reach. Give a very large room and set their places yourself. The skin is still being worked on; mesh and motion numbers (`BT_SK_*`) stay.

## Frame budgets, 24 Dec, 11:30 (all parts, and the open ocean)
The machine is full and shared: a time read today compares two things that take turns in one job (5,000 then 10,000 then 5,000 again), and is not a cost. Say so beside every figure. No testing programme now: proper tests come later on a quiet machine. A short comparison may hold the extra slots shut: `touch /tmp/aquarium-room.hold` (10 minutes; remove it after).
