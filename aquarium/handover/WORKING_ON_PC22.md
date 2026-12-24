# Working on the aquarium on PC22: the shared rules

23 Dec 2026, evening. The reef is live on the Lab's two screens, **devtest-l** and **devtest-r** (Room page, Lab, Aquarium), drawn by the RTX 4060. Several builders,
and now sessions on other scenes (`docs/AQUARIUM_NEW_SCENE.md`), work at once in one working tree. The goal, the owner's words: "really compelling and convincing".

**Live picture first.** The owner uses this PC and watches the Lab's screens. The RTX 4060 draws the aquarium and encodes devtest-l; the P4000
encodes devtest-r and carries the build session (owner, 23 Dec: a card for each screen), so a heavy job on either shows. The 4060 has under 1 GB of memory free: textures and meshes that go live must not grow it.
- Never restart or stop: the aquarium service, stream, room, Flask. Never run `aquarium.tools.publish`: send the lead the names of your files and folders (`publish --only`). Never change a screen or a mode. The lead does those (session "Acquarium core devtest deployment"). The service runs the working tree, also when it comes back after a crash: work in a scratch copy, and copy in only what runs and passes.
- Never use the RTX 4060 (nvidia-smi 0, Unreal adapter 0, CUDA 0). GPU work goes on the **P4000** (Unreal adapter 1, `CUDA_VISIBLE_DEVICES=1`).
- Processor: start everything heavy with `taskset -c 14-19 nice -n 19`, `OMP_NUM_THREADS=1`, one process at a time (two at most). All the builders share those six cores;
  - Whether there is room for more is measured on Windows, not in WSL. `/proc/stat` shows only WSL's own part: with cores 0-13 "idle" there (24 Dec, 06:55), all 20 threads of the chip (10 real cores) were 72-94 % busy, and Windows had promised 100 of its 111 GB of memory. `Get-Counter '\Hyper-V Hypervisor Logical Processor(*)\% Total Run Time'` tells the truth. `nice` in WSL does not make way for Windows programs.
  the rest belong to the live picture, the house and the owner. The live world has to finish a step every 16.7 ms.
- Before a render or other GPU job: `curl -s 127.0.0.1:8702/api/state`. If a session is live on north-screen or south-screen, don't start it; do code instead.
- Memory is short (Windows had 7 GB free, the cards 1 to 2 GB each, with everything running): one Unreal build session, ever.
- Windows come from `aquarium/service/views.py` (`windows()`), never from numbers in a scene file.
- Never contact any device in the house. Tests are cut off from it by `smconfig/isolate.py`; don't work round that.

**One Unreal build session, shared**, on the P4000, **in turns through the queue** (24 Dec): give your job to `aquarium/tools/unreal_jobs.py` and don't take the lock yourself.
`~/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs add <scene> --minutes 6 --who "<session>" "<tool of aquarium/tools> <arguments>" "<the next step>"` prints the job's id;
`... wait <id>` (in the background) ends when it has run, with the end of its output; `... list` shows the queue. The steps run in the working tree as it is at that moment. The lead's order comes first
(`unreal/jobs/order` in the workspace), then the scene whose level is open, then who has waited longest. A job over twice its minutes is stopped. Nothing starts while the drawing room's TVs show a live picture.
- Start (when `status` says it is not running): `... unreal_server start --adapter 1`. Stop it only to load a new plug-in build, under the lock, and start it again.
- Every command copies the whole of `aquarium/unreal/` from the working tree, so whatever is saved there reaches everybody: keep it in a state that compiles. Rebuild
  only the materials you changed (`materials water,sun`). A `level` is quick; leave the project with the level and materials that match the tree.
- Name your renders with your job's prefix (`sea_`, `reef_`, `fish_`, `night_`). Keep stills at 2560x1440 or less and clips short (120 frames, 1280x720): the card is slow and shared.
- `unreal_server` prints `DID NOT COMPILE` when a material fails: that is a failure, whatever else it prints. On the very first creation of the volume material it is a false alarm; run it again.

**The files are shared.** Edit in place with small edits, only the files or functions that your job owns. If you need a change elsewhere, message its owner. `git status` shows other people's
work: leave it. Commit your own paths with `git commit -- <paths>`, look at the diff first, push promptly. No stash, checkout, reset, clean, `add -A`, worktrees or branches.

**Judge it by eye.** Look at your own stills and at frames of your own clips, whole and in crops, against real photographs and the notes in `research_notes/`. Say what you saw, and say when nobody has looked.
Prior art before derivation. No reviewer loops. Tests: your own area's, in parts of a minute or two. Keep the note of your job in this folder true as you go; delete what is used up.
