# home-reef: the keeper's notes

What the keeper saw when it looked at each stage's card, for the next builder of this view. The owner's own answers, when there are any, are in
`aquarium/handover/wip/answers/home-reef.md` and outrank this.

## After the motion clip (24 Dec, 06:55)

The motion holds up in kind: the fish wriggle and row in and out, the crown is combed flat by the gust and stands up again. The card's own list of
what is wrong is right (the gust carries both fish out; no fish lies in the hollow; the fingers are all alike and pass through each other). Besides:

1. **At life size the heart of the scene is small and far back.** In the clip through the TVs the anemone is a sixth of the left TV's width, on
   top of a rock in the middle of the tank, and the fish are specks. The film is shot from 30 cm. The tank's front glass is the screen itself (the owner, 24 Dec), so it is
   1.65 x 0.93 m; where the anemone sits is ours to choose: put its rock in the front third of the tank, 15 to 25 cm behind the glass, near the eye's height, off the TV's
   centre. At the glass an 8 cm fish is about 185 pixels long on the TV; at the back of the tank, far less. The world and the put-together stages
   lay the tank out for this, and check it in a still through the real pane before anything else.
2. **The fingers are plain open tubes.** The film's are a bubble-tip anemone's: tapered, a swollen bulb below a pale blunt tip, closed ends,
   more of them and thicker for the crown's size, lying across each other. The shapes stage builds them so (closed tips at least: the open ends
   read as pipes even in grey).
3. **The right TV stands still** (the seahorse tank). It needs its own living thing by the put-together stage: the seahorses holding on by their
   tails and the slow drift of the sea grass are the least it takes.

The owner said yes to this clip's movement (24 Dec, 09:27), with no note.

## 24 Dec, 11:15: from the side-by-side reading of all scenes. Act on these in the stage you are in, or the next
- **Mesh names must be full paths** in `home-reef.json`: `/Game/Aquarium/HomeReef/SM_HomeReef_Clown` and so on, and must match what the shapes stage exports (the scene asks for `SM_HomeReef_AnemoneFoot`, the export makes `...FootA` and `...FootB`; the plug-in finds other looks only as `<mesh>_v1`).
- **The fish record's numbers are settled for all scenes** (`docs/AQUARIUM_PLATFORM.md`, "Settled now"): `k` = left forward, right forward, both up. Yours has the brake in `k[2]`: that goes to the extra numbers. Change it before the skins' shader is written, not after.
- `wpo_cm` counts only the body's own movement; the tank's squash (up to 16 cm) is added by the shared scene script.
- Your world's bookkeeping, urges and springs (`home_reef.py`, `home_reef_core.py`) are a starting point of the shared `base.py`, `life.py` and `solids.py`. Other builders read them; nobody edits them. Carry on as you are. You move onto the shared parts later, with the same counts as now.

**Live settings (24 Dec, 16:10).** The service now calls `setting(name, value)` on the world (b491ace37). This world has none yet, and `test_scenes.py` marks that as a known fault. You get it by standing on `aquarium/service/world/base.py` (handover/platform/base.md, "Settings"); do not write your own.

## 24 Dec, 19:35, on home-reef-shapes, looked at beside the film and the photographs
Good: the crown's fingers, the clownfish from every side, the fish half buried in the crown.
To correct, the first one first:
1. **The rock is too pale and too lumpy,** like dough with holes. The film's is browner and greener low down, crusted, with small sharp relief between the holes; ours is cream all over. Colour first, then the fine relief.
2. **The smooth cap of stone under each crown** shows as a plain disc from in front: break it up.
3. **The crown is too even:** a few long arching fingers, tufts and gaps; the front edge's short fingers must differ.
4. Four animals have no mesh: the yellow tang, the cleaner shrimp, the seahorse, the mandarin.

## 24 Dec, 19:35: the step is over its limit
`test_scenes.py::test_its_cost[home-reef]` read 6.8 ms against 6 on a calmer PC (load 6 to 10). Bring it under 6 with the move onto the shared parts.

- 24 Dec, 23:06. From 23:02:07 to 23:02:50 (penguins: to 23:03:52) the shared files in aquarium/scene, service and tools were, by mistake, those of 22:08. They are put back, and I found no edit of yours missing. **Any test, film or reading whose python started in those seconds ran on old code: run it again.** Look also that your last edit before 23:02 is still in its file.
