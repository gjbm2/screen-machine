# kelp: the keeper's notes

What the keeper saw when it looked at each stage's card, for the next builder of this view. The owner's own answers, when there are any, are in
`aquarium/handover/wip/answers/kelp.md` and outrank this.

## After the motion clip (24 Dec, 07:05)

It reads as a kelp forest in grey, and the swing is of the right kind: slow, the whole plant as one body, blades trailing. The card's own list of
what is wrong is right. In order of what a viewer would see:

1. **The blades.** The film's are broad (a hand and more across), long, crinkled along their edges, and so many that the near plant is one
   dark mass with holes of light in it. Ours are small pointed leaves on a visible bundle of stems. The shapes stage rebuilds the blade from
   the photographs (width, length, the ruffle, the float at its foot) and the count from the film, before anything else.
2. **The right TV is thin.** A few stems on a bare floor with far rocks: it reads as a sparse bed of saplings, not as the same forest. It wants
   one more plant in the middle distance crossing the frame top to bottom, and the frond at the glass with full-size blades. Check both TVs in a
   still before the world's numbers are tuned.
3. **The light is the scene.** In the film the water behind is bright and the kelp is dark against it, with sun through the thin blades at the
   edges (amber). Nothing to do in grey, but the put-together stage plans the materials for it: blades that let light through, a bright water
   column behind, shafts from the surface.
4. The swing is a little wider than the film's (the card says a ninth of the width against a fourteenth): bring it down with the water's strength.

## 24 Dec, 11:15: from the side-by-side reading of all scenes. Act on these in the stage you are in, or the next
- **The surge's phase is wrong.** `kelp.py` `surge()` sends a phase that already has the time in it (`wv[4] - wv[1] * (t + sea0)`). The plug-in works out `omega * time - phase` itself (`SMStateLink.h:45`), as `water.py:61` does for the reef (`w * t - angle`: read its docstring). As it is, the plants would sway at the wrong rate. Send a phase that stands still while the period does.
- **Mesh names must be full paths** in `kelp.json`: `/Game/Aquarium/Kelp/SM_Kelp_Blacksmith` and so on. The plug-in loads exactly the text it is given.
- `swell()` gives water in one form and `surge()` in another; the film tool's loss and the scene file's sight differ too. One set of numbers, in `kelp.json`.
- Your swimmers (`kelp_body.py`: `Bodies`, `_steer`, `_row`) and your look-round (`kelp.py`: `_wants`) are the starting point of the shared `fins.py` and `life.py` (`docs/AQUARIUM_PLATFORM.md`). Other builders read them; nobody edits them. Carry on as you are. You move onto the shared parts later, with the same counts as now.

## 24 Dec, 13:45, on the kelp plant's shapes (shapes.jpg, looked at beside the film)
Very good: the near frond, the floats, the torn blades, light through the blades. Not on the owner's page yet: he sees it when Unreal has drawn it.
For the stages that follow, the first one first:
1. **The near column on the left TV is thinner than the film's:** more and longer blades, overlapping from the frame's edge inward. That is the motion model's count and length, so the world's builder does it.
2. **The far forest:** the film has a pale wall of plants speckled with light; ours is separate plants in plain haze. Many cheap far plants, and the shared open water's shafts and moving light (`aquarium/handover/platform/open-water.md`).
3. **The floor is too bright and too even** under the right TV: in the photographs it falls into blue shade between the plants.
4. The engine's blade material must let light through by the thickness map, by the rule in `kelp-shapes.json`.

**Live settings (24 Dec, 16:10).** The service now calls `setting(name, value)` on the world (b491ace37). This world has none yet, and `test_scenes.py` marks that as a known fault. You get it by standing on `aquarium/service/world/base.py` (handover/platform/base.md, "Settings"); do not write your own.

- 24 Dec, 23:06. From 23:02:07 to 23:02:50 (penguins: to 23:03:52) the shared files in aquarium/scene, service and tools were, by mistake, those of 22:08. They are put back, and I found no edit of yours missing. **Any test, film or reading whose python started in those seconds ran on old code: run it again.** Look also that your last edit before 23:02 is still in its file.
