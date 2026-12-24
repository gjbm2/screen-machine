# Picking the scenes up again (the keeper's note; newest first)

**First in line since 20:40, 24 Dec (the owner):** two more scenes in the app soon: `open-ocean`, then `cichlid`. Each has a builder putting it together in Unreal; they write "READY FOR A FIRST PUBLISH" in the scene's `engine.md`. Then: the keeper looks at the stills and the clip, puts the record, preset and chooser picture in place, and gives the reef's lead the list for `publish --only`.

**24 Dec, 19:50, running again after the restart.** One builder a scene: `keep/run3.js`, run `wf_bafe1985-7ce` (stages in the script's VIEWS; each builder reads its own notes, so after another stop start the same script again without the finished views). Outside it, taken up again by their ids: open ocean's world `a4100cf9175fd6a0a`, open ocean in Unreal `a4f36a045f1d5b1b0`, bubbles `ad8453066920eafad`. Watchers: `cardwatch.sh`, `memguard.sh <pid of the keeper's claude>`.
Everything below is how it stood at the restart.

## Picking the scenes up after a restart of the PC (the keeper's note, 24 Dec, parked at 19:22)

Session "Aquarium scenes grind planning". Everything was stopped for the owner's full restart of the PC. The work is in the working tree and committed as it stood; half-made files are among it.

**Do this, in order**

1. `K=~/.claude/projects/-home-gjbm2-dev-screen-machine/562ac87f-4759-430e-8fde-0579980cecce/keep`. The keeper's scripts are there; `$K/scratchpad-1921/` is the code and notes of the whole old scratchpad, the builders' own folders included (larger pictures and films only in part). Copy back what a builder's note names.
2. The eight scenes: `Workflow({scriptPath: "$K/run2d.js", resumeFromRunId: "wf_0151ef41-3ed"})` in the same session. Finished stages come back at once up to the first unfinished one; anything after it may run again, so first check in the table below what is finished and take those stages out if they would be repeated. A stage begun again reads its own note first.
3. The three builders outside it (last three rows): send each a message by its id in the same session, or start a new one from its note.
4. Start `$K/cardwatch.sh` and `$K/memguard.sh` again.
5. Before Unreal is used: the reef lead's test of the graphics driver (`aquarium/handover/RESUME.md`). Queued Unreal jobs are files: `unreal_jobs list`.
6. Then the keeper's own list: look at `home-reef-shapes` and `terrarium-shapes` (review folder); the whaler shark (`aquarium/tools/open_ocean_whaler.py`) once the open ocean's world is finished; scenes onto the shared parts; meshes for kelp's eight animals; then each scene into Unreal.

| Stage | Builder | State | Where it was |
|---|---|---|---|
| cichlid: motion | `aa8ca27bb8900a4cf` | finished | |
| cichlid: shapes | `af372c15b7c5d55b5` | stopped in the middle | `wip/cichlid/shapes.md`. Last said: The heads are whole now, and from the front they read as mbuna. Waiting for the export and the keeper's picture. |
| cichlid: world | `a8b428f44bd7ad3b2` | stopped in the middle | `wip/cichlid/world.md`. Last said: The turn on the spot matches the film almost frame for frame. Checking the clip command's arguments before its turn comes, and writing up rounds 3 to 5. |
| deep-sea: motion | `a0f1ac01e1ff1b950` | finished | |
| deep-sea: shapes | `ab38f2496b3792663` | stopped in the middle | `wip/deep-sea/shapes.md`. Last said: That photo number was my guess, and it's a museum fish, not the gear. I'll point it at a real gear photograph once the search has run. Nobody is watching now, so the queue should move. |
| deep-sea: world | `ae76a42705d665e89` | stopped in the middle | `wip/deep-sea/world.md`. Last said: All parts compile. Now the whole world runs. |
| goldfish: motion | `a5671e38a40909367` | stopped in the middle | `wip/goldfish/motion.md`. Last said: Still queued. In the meantime I'll bring the tool's own header into line with how the fish now works. |
| home-reef: shapes | `aeafc57f3de0f6fdb` | finished | |
| home-reef: world | `a5386f780b7faad37` | stopped in the middle | `wip/home-reef/world.md`. Last said: The solver holds on the toy body: a fish thrown broadside and rolling at the glass stops without going through it (deepest 0.0 mm) and doesn't bounce. Back to waiting for the queue. |
| kelp: shapes | `a6b58297bfcb68389` | finished | |
| kelp: world | `acc89d2f04b98276d` | stopped in the middle | `wip/kelp/world.md`. Last said: It has its turn. I'll read the count while the film draws. |
| penguins: motion | `a42d67f3481cd8d9a` | finished | |
| penguins: shapes | `a4d94141301147c69` | stopped in the middle | `wip/penguins/shapes.md`. Last said: Names match. I'll write up rounds two and three. |
| penguins: world | `ac434a573c9e70ce3` | stopped in the middle | `wip/penguins/world.md`. Last said: Others' jobs fill the queue. The queued job reads my files when it starts, so I'll make the steering changes now: longer legs, straighter choices, fewer about-turns. |
| planted: motion | `afde29d1526a1a85f` | finished | |
| planted: shapes | `a5faa74b69d6712a7` | stopped in the middle | `wip/planted/shapes.md`. Last said: Since the job reads its list when it starts, I'll have that one turn also do the export and the movement poses, within its nine minutes. |
| planted: world | `a2fdbcaf43dfb9945` | stopped in the middle | `wip/planted/world.md`. Last said: While the job waits in the queue, I write round 3 into the note. |
| tank-shell: build | `aec9a959baa1303f6` | finished | |
| tank-shell: engine | `aae003808dfd2da22` | stopped in the middle | `wip/tank-shell/engine.md`. Last said: It is moving. Waiting on in loops. |
| terrarium: motion | `ae95fc6e404a924e5` | finished | |
| terrarium: shapes | `a320a9a86c604466f` | stopped in the middle | `wip/terrarium/shapes.md`. Last said: Still queued behind other jobs. I'll keep waiting. |
| terrarium: world | `a4040c05f648a9097` | stopped in the middle | `wip/terrarium/world.md`. Last said: My wait script matched the word in the echoed listing. Fixing that and waiting properly. |
| Bubbles drawn in Unreal | `ad8453066920eafad` | parked | `aquarium/handover/platform/bubbles.md`, `aq_bubbles.py` |
| Open ocean's world | `a4100cf9175fd6a0a` | parked | `wip/open-ocean/world.md` |
| Open ocean put together in Unreal | `a4f36a045f1d5b1b0` | parked | `wip/open-ocean/engine.md`, `tools/open_ocean_engine.py` |

The platform's seven parts (`wf_90c1a83b-5fc`) and the open ocean's tests (`wf_25fce0f4-b4c`) are finished: do not run them again.

**Open ocean, from its builders' last words (19:22).** Unreal: run the offline compile (`dry.py --compile`) before the build session comes back, because `24-175511-open-ocean` in the queue will pick up the uncompiled `OF_DARK` edit. World: no turning drum in three seeds; tests not run again since the last changes; one of the two TVs is often nearly empty; the scene file's shark should name `/Game/Aquarium/OpenOcean/SM_OpenOcean_Whaler`.
The P4000 hung at 17:07 and 18:58 (`DXGI_ERROR_DEVICE_HUNG`), and the build session ended each time; the cause is not known. The second came 52 s after an open-ocean still.
