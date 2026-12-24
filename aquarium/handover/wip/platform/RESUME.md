# Picking the scenes up after a restart of the PC (the keeper's note, 24 Dec, 15:05)

Session "Aquarium scenes grind planning". A restart stops every builder in the middle of its work; their files are on the disk, in the working tree, most of them not committed.

1. `git status --short aquarium docs`: commit a finished stage by its own paths; leave a half-made one where it is. Every builder keeps a note in `aquarium/handover/wip/<view>/`.
2. The keeper's scripts are kept in `~/.claude/projects/-home-gjbm2-dev-screen-machine/562ac87f-4759-430e-8fde-0579980cecce/keep/`: `run2d.js` (the eight scenes, run `wf_0151ef41-3ed`), `platform.js` (`wf_90c1a83b-5fc`), `ocean.js` (`wf_25fce0f4-b4c`). In the same session each is taken up again by its run id: finished stages come back at once, the others start again and read their own notes first.
3. Two builders run outside those: "Bubbles drawn in Unreal" (`aquarium/handover/platform/bubbles.md`, `aq_bubbles.py`) and "Open ocean's world" (`aquarium/handover/wip/open-ocean/world.md`).
4. Start again: `cardwatch.sh` (new review cards) and `memguard.sh`. The Unreal queue is the reef's lead's; its waiting jobs are files and should still be there: look with `unreal_jobs list`.
5. Before Unreal is used: the lead's test of the graphics driver (`aquarium/handover/RESUME.md`).
