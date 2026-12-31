# The reef's answers for tomorrow's brief (lead, 24 Dec, 00:10)

"Measured" was read off tonight; "about" is my judgement; the rest says "don't know". On PC22 the reef ran from 18:40 to 00:10; the laptop's days before are not in here.

## 1. Where the hours went (about, this evening, lead and builders together)
Getting it running (copying Unreal, compiler, admin rights) 1 h of 5.5. After that, of the builders' time: world code and its tests 35 %, offline films 15 %, Unreal work 15 %, waiting for the lock or for a crowded processor 20 %, redoing 10 %, research 5 % (most was there already).
The slowest single thing was the new layout: written by 22:41, on the screens-to-be at 00:00, because of the queue, an import cut off by a reload, and stills that took 5 to 11 minutes on a full machine.

## 2. What the owner corrected, and what would have caught it
| Words | Caught earlier by |
|---|---|
| "the rays of light ... are always at the same ~20 degree angle"; "daylight change setting should surely vary angle of incident sunlight too" | stills at 5 hours side by side before calling light done |
| "at night there should be moonlight", then "a lot of light for a notionally moonlit scene...seems a bit ott" | a photograph of a real moonlit reef next to the still; a number for it in the test |
| "neither of the dev windows now shows any sand"; "I don't see an awful lot of sea surface" | measuring sand and surface share per window whenever `views.windows()` changes (`tools/reef_sketch.py` does it now) |
| "I'd have thought to see much larger schools"; "one of the most beautiful things is watching very large schools" | asking first: what is the one thing you want to see here? |
| "shouldn't more of the sealife engage with the anemones and other coral features?" | asking what each animal does all day, not only how it swims |
| "why are we still waiting for better sea surface logic??"; "I'm getting impatient" | publishing each finished part alone, sooner |
| "take the viewpoint geometry from the room config" | no site number in code (already a rule) |
| "animals are animals ... we don't want to stage things" (to the big tank; holds for all) | now in `AQUARIUM_NEW_SCENE.md` |

Approved from a grey offline clip of 24 s: the fishing boat's water. A clip answered in one line what stills had left open for hours.

## 3. What others will need
| What | File | General? |
|---|---|---|
| Hour, sun, moon, season | `service/daylight.py` + a scene's `day.yaml` | yes; a scene gives its own keys |
| Start, watch, restart an engine | `service/supervisor.py` | yes; since tonight it waits 2 minutes for a new material's first draw |
| Windows from the room's layout | `service/views.py` | yes |
| Sea surface, caustics, beams | SMSea, `surface.hlsl`, `sun_light.hlsl` | for open water; a tank needs a flat, ruffled version |
| Breeze | `service/breeze.py`, plug-in round | open water only |
| Swimming, kicks, turning | `world/animals.py`, `kicks.py`, `body.py` | fish in general; `species.json` row each |
| Ways through rock | `world/way.py`, `terrain.py` | any distance grid |
| Big schools | `handover/wip/schools` | yes, when landed |
| Anemones, closing and swaying | `world/anemones.py`, `anemone*.hlsl` | any soft thing on a foot; plants would need their own shape |
| Coral, sand, rock shaders | `aq_materials.py` | sand and rock yes; coral for reefs |
| Offline looks at a window | `reef_sketch.py`, `day_stills.py --day <file>` | sketch: any grid. `day_stills` opens the reef's level by name: make that an argument |

## 4. What collides
Worst first: (1) the one Unreal session and its open level; (2) `aq_materials.py`, `aq_level.py`: every command copies the whole tree, so one person's half-saved file breaks everybody; (3) `sim.py`, `brain.py`, `runner.py`: anemones, reef life, schools, Breeze and the scene switch all touched them tonight, and each had to be refitted to the one before; (4) the plug-in's record layout; (5) `reef.json` in one shared folder: without the switch, the reef's anemones would appear in every scene.
For eight at once: each scene only adds files (`aq_<scene>.py`, `<scene>_*.hlsl`, `world/<scene>.py`, `scene/<scene>.*`), and one person alone changes the shared ones.

## 5. What stopped us
The lock; memory (P4000 7,994 of 8,192 MB with a session and a test on it); a crowded processor; the Lab switched away; a reload that killed jobs in the middle.

## 6. Research written beforehand
Held: water optics, the mirror seen from below, swimming numbers, schooling rules, the art direction's shares. Wrong or missing: nothing on schools above a few hundred with a step budget; nothing on night light; nothing on what animals do with corals. `kelp-and-school.md` had the large-school numbers, but nobody working on the reef knew. An index by question would help.

## 7. How far offline carried
Settled offline: layout, sand and surface shares, routes, all behaviour, the boat's water, the anemones' movement. Only seen in Unreal: colour and brightness of water, corals near white from a wrong pairing, detail that loads late, ragged fish edges in stills (not there live), 10 s stalls on new materials.

## 8. Helpers
Eight at once: too many for six cores and one lock. Four now. By area (sea, light, schools, swimming, look, anemones) worked. Collided: everyone in `brain.py` and `sim.py`. Idle: whoever needed Unreal. Next time per scene: one on the world, one on look and layout (offline until the still), and one shared person who alone runs Unreal and the plug-in.

## 9. Costs (measured tonight, machine busy)
| | |
|---|---|
| Import: 274 meshes, 156 textures | about 13 min the first time, 3 s when nothing changed |
| All materials | 6 min. A named few: 1 to 5 min |
| Level, 8,134 pieces | 88 s |
| Still 2560x1440 with fish | 275 to 669 s; 1280x720 without fish 31 to 36 s |
| Two-window speed test | 2.5 min |
| Publish | under a minute; then about 75 s before both windows are live, the first time on a card |
| Plug-in from nothing | 18.6 min with 2 jobs |
| World step, 1,681 animals | 2.9 ms median, 8 to 9.5 p99; anemones add 0.5 |
| Boat film 960x540 | about 4.5 s a frame, one core |
| Live, RTX 4060, two windows 2560x1440 | 39 frames a second; render thread 24 ms, card 15 ms |

Cost the live picture frames: load 30 on the processor (sessions' jobs outside cores 14-19): 15 and 25 frames a second instead of 37.

## 10. A paragraph for AQUARIUM_NEW_SCENE.md
"Stills lie in three ways: detail that has not loaded yet looks like blocks (take a second one), fast fish look torn, and a still with fish costs ten times one without. Judge light and layout from 1280x720 without fish; judge fish only in the running engine (`two.sh`)."

## 11. A new view at 09:00
First hour: ask nothing; find one real film and three photographs, write what must be seen in the first ten seconds, and number them. Second hour: layout as a distance grid, through both windows, with shares measured. Third hour: one animal moving in that grey layout. Show at noon: a 20 s grey clip through both windows beside the real film. No Unreal before that.

## 12. What the reef still needs
Wind and bending bodies: 1 hold of about an hour. Large schools: 3 to 5 h offline, no hold but a look on the real engine. Reef life: 2 to 4 h. Speed of the render thread with two windows: half a day, several holds (don't know if 60 can be reached). Animals' shadows proved: 1 short hold. Boat: hull tomorrow, then 1 to 2 days with a plug-in build. Eight to ten holds in all.

# As lead

## A. The Unreal session as a queue
About 25 to 30 holds since 20:00 (not logged; `session.log` cannot tell them apart). Typical 1 to 6 minutes; the long ones 13 (import), 12 and 31 (stills on a full machine). Longest wait seen: 32 minutes (big tank). Busy about 70 % after 21:00. It cannot carry eleven scenes as it is used now. It might if stills are 720p without fish and materials are built by name: then about 10 jobs an hour.
A real queue: a folder of job files (scene, steps, minutes expected, who to tell), one runner that takes them in the order the lead sets, groups jobs of one scene to save level changes, logs start, end and result, and skips what fails. flock is not first come, first served, and a killed job leaves Unreal working on.

## B. What must land before more scenes start
1. The scene switch: patch ready, a restart and a check, half an hour. It is what keeps one scene's data out of another.
2. The plug-in round (Breeze, bending bodies, `k`): compiled; about an hour in Unreal. The jellies' points message is to be built on top of it (incremental). The boat's wave map later. One build can carry all of these if nobody changes the record layout twice: collect every scene's per-animal needs first.
3. `day_stills` and the level tools with the scene as an argument, and the job runner: about 2 hours.
4. The tank shell: not started, nobody has it. Five of the eight need it (home-reef, planted, goldfish, cichlid, terrarium): do it once, first.

## C. With the live service and its engine stopped for the day
1. **A second session on the 4060: yes on the card, tight in Windows' memory.** Stop: `scripts/ctl stop aquarium`; the Lab on art or Gallery, with nothing live on north or south; the fire tests off that card. `unreal_server` knows one session (one project, one pid file, one port, one lock): it needs a second project folder and a session number first. About 2 hours, and not tried.
2. **Memory (measured 00:05).** Windows: 9.7 GB free of 64, and only 12 GB left of what programs may reserve. One editor session holds 6.8 GB and reserves 16. The live engine, idle, holds 3.4 and reserves 5.3. So stopping it leaves about 17 GB to reserve and a second session needs about 16: **too close to start as things are.** WSL reserves 34 while its programs use about 15; restarting WSL gives most of that back and kills every session, so it can only be done before the day starts, by the owner. Cards: the 4060 goes from 6.8 GB in use live to about 1.5 to 3 (the desktop); the P4000 is unchanged (session 5.3) and loses the job of sending devtest-r.
3. **Cores:** 6 to 19 for builders, 0 to 5 for the house, the app and Windows. Unreal's shader compiling runs on Windows and does not keep to any of this; give it 4 of them when a big material build runs.
4. **The scene switch** can land first thing. The half hour was only to keep two changes apart on a live picture.
5. **Off limits still:** north and south and whatever is live on them; the desktop on the 4060 (keep 1.5 GB of that card free, and no job that fills it for minutes while the owner works); room_service, Flask, stream; every device in the house; `publish` by anyone but the lead.

## D. Shared rules broken today
| Rule | By | Cost |
|---|---|---|
| Heavy jobs on cores 14-19 only | fire tests, one big-tank trace | the live picture at 15 to 25 frames a second while the owner watched |
| Look before you call it done | me: sand and surface shares after moving the windows; a night I had approved from a still | two corrections by the owner |
| A test loosened to pass | one builder, the step time | sent back; an hour |
| The order of the queue | flock: a session that had waited 32 minutes took the turn just before mine | 10 minutes |
The rule I would add: nothing is "nearly done" for more than an hour; publish the part that is finished.

## E. Many scenes in one project
The content is 1.5 GB for the reef, copied into two slots; 813 GB of disk are free. With eleven scenes a full copy grows with all of them, though only changed files are copied. Memory on the live card depends on the level that is open, not on the project, as long as no level refers to another's assets. A scene change is a new level in the same engine: don't know, never measured; a new engine takes 25 to 30 s, and up to 75 the first time a card draws the materials. Warm each scene once on the 4060 after every publish (`aquarium/handover/wip/lead/warm.py`).
