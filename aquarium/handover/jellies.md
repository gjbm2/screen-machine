# Jellyfish: the job's note

Session: "Next aquarium scene style picker". Started 23 Dec 2026.

**The owner's brief, 23 Dec, evening:** "the most compelling jelly tank I've ever seen was I think at the Boston Aquarium. It was quite dark, with some black light (I think) and phosphorescent jellyfish
were moving within it, along with tiny particles (because of the uv). it was arresting. That is the sort of thing we want I think. The models and the deformations and the fluency of the movements (and then the
swarming/schooling) is what makes this compelling NOT any sort of backdrop etc." And: "you'll need to do real research into the jellyfish mesh for this to work. There is lots of prior art I'm sure. We should use it."

This replaces the lit blue tank of `research_notes/Aquarium views/jellies.md` and the changing lamps; that note's biology and engine facts still hold.

**What follows from it**
- Glow adds up along the line of sight, whichever bell is in front. So the bells can be drawn additively, with no sorting: the old note's biggest engine risk goes.
- The effort goes into the mesh, the deformation, the trailing parts, the group and the particles that show the water moving. No tank, panel or lamps in view.

**In work (23 Dec, 21:45)**
- Research, four notes to come in `research_notes/Aquarium views/`: `jellies-glow-reference.md` (the Boston tank), `jellies-mesh-prior-art.md`, `jellies-deformation.md`, `jellies-motion.md`.
- `aquarium/service/world/jellies.py`: a first simulation (bell as a bending curve, two-roll water, trailing strands). It runs but has not been judged; expect it to change with the research. Nothing uses it.

**Agreed with the reef's lead (23 Dec)**
- No edits to the Unreal plug-in in the tree until the sea is published. The strands' message is written as new files, with the smallest hooks into `SMProtocol.h` and `SMStateLink.cpp`, in scratch until then.
- Look at how the anemones use the "species" feed first: it may do for the bells.
- Stills are fitted into the Unreal queue when the mesh and material are ready. The switch's design goes to the lead before any edit to `config.py`, `__main__.py`, `runner.py` or `publish.py`.
- One niced process at a time on cores 14-19.
