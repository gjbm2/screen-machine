# Jellyfish: the job's note

Session: "Next aquarium scene style picker". Started 23 Dec 2026.

**The owner's brief, 23 Dec, evening:** "the most compelling jelly tank I've ever seen was I think at the Boston Aquarium. It was quite dark, with some black light (I think) and phosphorescent jellyfish
were moving within it, along with tiny particles (because of the uv). it was arresting. That is the sort of thing we want I think. The models and the deformations and the fluency of the movements (and then the
swarming/schooling) is what makes this compelling NOT any sort of backdrop etc." And: "you'll need to do real research into the jellyfish mesh for this to work. There is lots of prior art I'm sure. We should use it."

This replaces the lit blue tank of `research_notes/Aquarium views/jellies.md` and the changing lamps; that note's biology and engine facts still hold.

**Pictures (23 Dec, 21:45).** The owner sent one ("one poss. visual reference. find others"): about fifteen moon jellies in blue-violet light on near-black, at every angle, some face-on; four bright rings, fine lines
running out to a bright rim, a hair-like fringe, dim blue ghosts further back, small specks. A board of twelve is at `C:\Users\Greg\Pictures\jelly-references.jpg`; the pictures stay out of git.
- **Boston, very likely found:** the New England Aquarium shows crystal jellies (*Aequorea*) under black light: faint violet bodies, a vivid green ring of dots at the rim, near-black water (2 and 3 on the board).
  https://www.neaq.org/illumination-under-the-ocean-understanding-bioluminescence-and-biofluorescence/ and https://www.neaq.org/jelly-culturing-at-the-aquarium/
- Others on the board:
  - 4: "Jellyfish's blues", Céline DILIS, BY-NC-SA: https://www.flickr.com/photos/130985743@N06/22526758218
  - 7: "Neon Blue Jellyfish", trindade.joao, BY: https://www.flickr.com/photos/11091003@N02/4765269237
  - 8: "Jellyfish!", Sam Howzit, BY: https://www.flickr.com/photos/12508217@N08/4806542941
  - 9: "Crystal jelly - Aequorea victoria", CorruptKitten, BY-SA: https://www.flickr.com/photos/88025588@N00/2112559044
  - 11: "Green fluorescent jellyfish @ Georgia Aquarium", Lars Juhl Jensen, BY: https://www.flickr.com/photos/24302237@N06/6371309903
  - 12: https://www.pakutaso.com/en/20160105021post-6655.html
- **The owner on them:** "the visual references are good. we could allow uv source to shift gradually (like it does with other live art scenes) to vary the colours we see. What's important is that any colour
  changes etc. don't distract from the real art which is watching the jellyfish deform fluently at high resolution."
  So: the light's colour drifts too slowly to be noticed happening, never a feature of its own; and pixels go to the animals. An unlit, dark scene needs none of the reef's lighting, so aim for full 4K inside the engine, not the reef's half.
- **Proposed, for the owner to judge:** moon jellies as the heroes (1, 4, 5), with crystal jellies and their green rims among them (2, 9).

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
