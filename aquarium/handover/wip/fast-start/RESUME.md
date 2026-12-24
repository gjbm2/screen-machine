# A faster start of the engine: the same editor, less of it (24 Dec 2026)

Copy: `C:\Users\Greg\sm-aquarium\unreal\FastStart` (made from Live_b, 24 Dec 09:50). Results, logs and stills in its `bench/`. Not live.

- `bench.sh run <variants> <scenes> [--times n] [--still]`: times starts on the P4000 with a replayed moment of the real reef and big tank. Variants: `variants.json`.
- `before` (318 plug-ins): reef 21.0 s warm. `own` (our plug-in only): reef 14.5 to 14.7 s, big tank 16.8 -> 11.5 s. The pictures agree to within `before`'s own run-to-run difference.
- **Trap: the FIRST start after the plug-in list changes** recompiles 4 engine materials and the global shaders (160 s), and that start drew the reef **without any fog**. From the second on: nothing compiled, right picture.
  The shaders are in the machine-wide cache (Zen), so any copy warms them for all. Publish must never let the owner get that first start.
- The slot's `Config/DefaultInput.ini` names EnhancedInput's classes: without that plug-in the engine trips over them and spends 5 s sending reports. Set to the engine's own (`variants.json`, `-ini:Input`).

## 10:35: what is in
- `slot_lean.py`: what publish would write into a slot (our plug-in only; the editor's translated names off; EnhancedInput's classes replaced). `lead.patch`: publish.py, config.py, __main__.py. Not applied.
- Measured in the engine's log (PC 85 to 97 % busy): plug-ins 6.5 s, translated names 1.0 s, the engine's 1.7 GB cache file 1.0 s (`-DDC=(ZenLocal)`), 14 settings one a frame 0.3 s.
- Tried and left out: `-nogpucrashdebugging`, `-noraytracing` (nothing measurable; the second cannot be judged on the P4000). Engine self-tests 0.3 s, landscape tools 0.4 s, shader source hashing 1.2 s: no switch in the source.
- `-ini:` on the command line makes the engine keep a second copy of its settings: write the slot's Config instead.

## 11:20: finished, for the lead to apply (nothing is live)
First picture in seconds, PC 91 to 100 % busy, P4000, warm, in turns, no missing shader maps:

| | before | after |
|---|---|---|
| reef, one window | 22.97 22.43 23.27 | 14.17 14.24 14.52 |
| big tank, one window | 20.5 21.95 21.27 | 12.61 14.31 12.97 |
| reef, two windows | 23.86 22.52 23.08 | **23.21** 14.52 14.27 |
| reef, one window, last pair | 24.95 | **18.17** |

- **The two slow "after" starts** lost 7.8 and 4.2 s at one line, just after "RHI D3D12 with Feature Level SM6 is supported" (0.1 to 0.2 s normally). The old set-up has it too: 5 of 79 older engine logs here waited 2.7 to 10.1 s there. In the source, that is where the engine lets go of the graphics devices it opened to look at the cards. Cause not found, no cure tried. In this bench: 2 long and one of 1.2 s in the short-list starts, one of 0.7 s in the old ones; too few to say the rate is the same.
- Pictures: the same by eye in both scenes, at the start and after reef -> big tank -> reef. By number, before with after: reef 1.8 to 2.5 levels (before with before 1.8 to 2.3), big tank 1.5 (0.5): the water's phase, because the settings now go at once; 0.49 with them one by one.
- Scene changes in one engine work with the short list, one window and two. One window: big tank 1.8 -> 1.2 s, reef 2.7 -> 2.2 s.
- Memory, reef, one window: 3.5 -> 2.7 GB in memory; two windows 3.7 -> 2.9. Card about 55 MB less.
- Everything the copy's content names (full scan): engine modules, SMAquarium, and Interchange's import leftovers. No other plug-in.
- To apply: copy `slot_lean.py` to `aquarium/tools/`, `git apply lead.patch` (checked against the tree at 11:03), publish with `--no-restart`, start the new slot once on the P4000 with nobody watching and wait for its shaders, start it again and see no "Missing cached shadermap", then restart the service. The patched publish and service were never run.
- Not checked: the RTX 4060, other scenes, a long run, day into night, a start after a reboot with Zen not running, a quiet PC.

# The cooked, stand-alone program (second builder, 24 Dec, from 11:18). Not live

Project: `C:\Users\Greg\sm-aquarium\unreal\FastCook` (Live_b's content, the repo's Source, our plug-in alone); the result in its `Staged/Windows` (1.25 GB). `slot_program.py <slot>` makes it: copy, build, cook, stage, check.
`win_job.sh` runs a heavy Windows program on three processors, paused while anybody watches (`win_tree.ps1`); stop it with a plain kill and it ends what it started.
- 11:34: the Game target compiles and links with no change to our source. 11:54: cooked, 1,061 packages. It draws the reef at 60 frames a second on the P4000.
- Traps found: the engine also cooks shader model 5 for D3D11 unless `!D3D11TargetedShaderFormats=ClearArray`; the cook ends with exit 1 for two harmless Niagara settings (judge it by its log); a source file put back with its old date is not compiled again.
- Times, PC full: first cook 3.5 min with most shaders known; nothing changed 3 min in all (cook 14 s of it); the jack changed (9 files) 2 min 46 s; one source file changed 1 min 49 s for the program.
- `Failed to create pipeline state` 24 times at the start on the P4000: the program prepares every global shader, this old card refuses some. Variant `cooked_quiet` leaves that out (`r.PSOPrecache.GlobalShaders=0`).
- From 11:21 the PC is unwell: Windows starts nothing for minutes (11:21 to 11:30, 12:25 to 12:33), the RTX 4060's driver was reset at 11:29:27, wsl.exe 17264 (VS Code's) spins on 8 processors. Starts of both kinds then take 5 to 59 s and some lose
  a frame for over 10 s and end. Told to the lead. Timings from then on count only against runs taken in turns with them.
- 14:06: the big tank could not be opened: "always cook" folders leave levels out, only the default one (Reef) was packed, and the program then ends by itself (exit 0). `slot_program.py` now names every level of the slot (`+MapsToCook`) and stops when one is not in the result. Tested: the big tank starts, 11.2 s to the picture on a full PC, 60 frames a second.
- Patches: `lead.patch` first, then `cooked.patch` (config.command() starts `<slot>/Program/.../Aquarium.exe` when the slot has one, else the editor; publish.py makes it, `--editor` leaves it out). Tests on a patched copy: 115 pass; the one that failed wants a stream_service file that my copy did not have.
- Never run on the RTX 4060.

## 14:52: stopped by the lead, and what is still to be timed
The graphics driver freezes on both cards for over 30 s at a time (`../../RESUME.md`), since about 11:20. Every start measured after that, of the editor and of the cooked program, is worthless as a time, and the engines that ended "the GPU did not finish a frame" or "the video encoder has stopped answering" were of both kinds. `/tmp/aquarium-bench.hold` holds the bench until the lead takes it away.
What does stand: the program builds, cooks, opens both levels and draws both like the editor; memory and frame times of the runs that ran.
When the PC is healthy, in this order (P4000, nobody watching, 6 GB free):
1. `bench.sh run before,after,cooked reef big-tank --times 3 --still` (the three set-ups in turns: the only fair comparison).
2. `bench.sh run after,cooked reef --times 1 --still --then big-tank reef`, and the same with `--views 2`: the cooked program has NEVER yet changed level in one engine (each try was cut short by a freeze).
3. `bench.sh run cooked,cooked_quiet reef --times 3`: whether preparing every global shader costs time at the start.
4. The pictures: the big anemone in the left middle was missing in the first still of 12:0x (`cooked_reef_3`), and there in every later one looked at (6, 8, 12, 13, quiet_1). Cause not found.
5. Ten starts of `cooked` in a row, for how often one ends by itself. Then once on the RTX 4060, by the lead.
The staged program (`unreal/FastCook/Staged/Windows`) is from Live_b as it was at 14:04; make it again (3 min) when Live_b has changed: `slot_program.py <Live_b> --to <FastCook>/Staged/Windows`.

## 18:50: five runs with the driver healthy, PC 100 % busy, then stopped by the lead
First picture in seconds, in turns, P4000: short list 49.1, 56.0; stand-alone program 62.2, 80.3, 83.0. Four of the five ended with "no picture" after the change of scene; the one full change by the stand-alone program (reef to big tank) took 48 s.
So on a full PC the stand-alone program is NOT shown to be faster, and changing scene in it is not shown to work reliably. It does not go live. The short list has not been compared with today's set-up on a full PC either (live, 18:16 and 18:20: 63 and 67 s after the click, on the other card).
Needed before either is called faster: `before,after,cooked` in turns, with the other work on the PC held still, at a time agreed with the owner.
