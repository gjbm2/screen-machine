# Working on the aquarium on PC22: the shared rules

23 Dec 2026, evening. The reef is live on the Lab's two screens, **devtest-l** and **devtest-r** (Room page, Lab, Aquarium), drawn by the RTX 4060. Several builders,
and now sessions on other scenes (`docs/AQUARIUM_NEW_SCENE.md`), work at once in one working tree. The goal, the owner's words: "really compelling and convincing".

**Live picture first.** The owner uses this PC and watches the Lab's screens. The RTX 4060 draws the aquarium and encodes devtest-l; the P4000
encodes devtest-r and carries the build session (owner, 23 Dec: a card for each screen), so a heavy job on either shows. The 4060 has under 1 GB of memory free: textures and meshes that go live must not grow it.
- Never restart or stop: the aquarium service, stream, room, Flask. Never run `aquarium.tools.publish`: send the lead the names of your files and folders (`publish --only`). Never change a screen or a mode. The lead does those (session "Acquarium core devtest deployment"). The service runs the working tree, also when it comes back after a crash: work in a scratch copy, and copy in only what runs and passes.
- Never use the RTX 4060 (nvidia-smi 0, Unreal adapter 0, CUDA 0). GPU work goes on the **P4000** (Unreal adapter 1, `CUDA_VISIBLE_DEVICES=1`).
- **Processor: start everything heavy through `aquarium/tools/builder_cpu.sh <command>`**, scripts of your helpers included; never by `taskset`, `nice` or `chrt` yourself. It gives a slot on cores 14-19. **While anybody watches an aquarium two jobs in the
- **More jobs when the chip has room (24 Dec):** besides the ordinary slots, up to six extra ones open for everybody, one at a time, after the whole chip (Windows and Linux together) has been under 85 % for 20 s with memory free on both sides. Over 95 % they pause, last opened first;
  a paused one takes the next free ordinary slot. None while any screen is live, while an aquarium is watched, or when that cannot be told. `cat /tmp/aquarium-room` says how many are open and why. `aquarium/tools/chip_room.py` decides; the queue starts it, and it ends by itself.
  **For a timing test: `touch /tmp/aquarium-room.hold`** shuts them for 10 minutes; remove it when done.
  whole machine go on** (one of slot 7, one of all the others), and those pause for 15 s whenever the live animals' steps come late; the rest wait. So keep each job short, and let the one that answers the
  owner go first. (24 Dec: the owner's reef took 47 s to start and ran at 36 frames a second, because builders' jobs had filled the processor.)
  - `nice` and SCHED_IDLE in WSL do not make way for Windows programs: Windows sees all of WSL as one busy program, and Unreal is a Windows program.
  - Whether there is room for more is measured on Windows, not in WSL: `Get-Counter '\Hyper-V Hypervisor Logical Processor(_Total)\% Total Run Time'`. The live world has to finish a step every 16.7 ms.
- **Slots of their own**, one job at a time each: 7 the big tank's lead (`BUILDER_SLOTS=7`), 8 the fishing boat (`BUILDER_SLOTS=8`, 24 Dec, until it is in). Nobody keeps a slot between jobs: no script that runs a list of its own inside one slot.
- Before a render or other GPU job: `curl -s 127.0.0.1:8702/api/state`. If a session is live on north-screen or south-screen, don't start it; do code instead.
- Memory is short (Windows had 7 GB free, the cards 1 to 2 GB each, with everything running): one Unreal build session, ever.
- Windows come from `aquarium/service/views.py` (`windows()`), never from numbers in a scene file.
- Never contact any device in the house. Tests are cut off from it by `smconfig/isolate.py`; don't work round that.

**One Unreal build session, shared**, on the P4000, **in turns through the queue** (24 Dec): give your job to `aquarium/tools/unreal_jobs.py` and don't take the lock yourself.
`~/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs add <scene> --minutes 6 --who "<session>" "<tool of aquarium/tools> <arguments>" "<the next step>"` prints the job's id;
`... wait <id>` (in the background) ends when it has run, with the end of its output; `... list` shows the queue. The steps run in the working tree as it is at that moment. The lead's order comes first
(`unreal/jobs/order` in the workspace), then the scene whose level is open, then who has waited longest. A job over twice its minutes is stopped. While the drawing room's TVs or the Lab's screens show a live picture, jobs go on slower: two processors, and after each a rest as long as the job took.
- **It closes itself after 10 minutes unused (owner, 26 Dec), and the queue opens it for the next job:** no need to start or keep one. Work outside the queue holds the lock.
- Start (when `status` says it is not running): `... unreal_server start --adapter 1`. Stop it only to load a new plug-in build, under the lock, and start it again.
- Every command copies the whole of `aquarium/unreal/` from the working tree, so whatever is saved there reaches everybody: keep it in a state that compiles. Rebuild
  only the materials you changed (`materials water,sun`). A `level` is quick; leave the project with the level and materials that match the tree.
- Name your renders with your job's prefix (`sea_`, `reef_`, `fish_`, `night_`). Keep stills at 2560x1440 or less and clips short (120 frames, 1280x720): the card is slow and shared.
- `unreal_server` prints `DID NOT COMPILE` when a material fails: that is a failure, whatever else it prints. On the very first creation of the volume material it is a false alarm; run it again.

**The files are shared.** Edit in place with small edits, only the files or functions that your job owns. If you need a change elsewhere, message its owner. `git status` shows other people's
work: leave it. Commit your own paths with `git commit -- <paths>`, look at the diff first, push promptly. No stash, checkout, reset, clean, `add -A`, worktrees or branches.

**Judge it by eye.** Look at your own stills and at frames of your own clips, whole and in crops, against real photographs and the notes in `research_notes/`. Say what you saw, and say when nobody has looked.
Prior art before derivation. No reviewer loops. Tests: your own area's, in parts of a minute or two. Keep the note of your job in this folder true as you go; delete what is used up.
