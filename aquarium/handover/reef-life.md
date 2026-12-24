# Reef life: animals that live with the corals

23 Dec 2026, PC22. The owner: "shouldn't more of the sealife engage with the anemones and other coral features?"
Code: `aquarium/service/world/features.py`, called from `brain.py` (search it for `features.`). Tests: `service/tests/test_features.py`, `test_features_more.py`.

## How it works

`reef.json` gives each coral its foot (`at`), the way it grows (`up`), its `radius` and `height` in metres (`tools/layout.py`). `Colonies` reads them. At the start each
group that lives by corals chooses its own from those a window really shows (in the frame, no rock before them, 1.1 to 6 m behind the glass), the windows taking turns. A humbug
colony's coral stands at least 0.4 m inside the picture and a chromis cloud's 0.7 m, so that what frightens them is in the picture too. No place, mouthful or resting spot lies in an anemone
(`_stung`): those are for its guests. A cloud always has at least two more places than fish. So a new layout needs no change here. Everything about places is worked out then; later there is only a small decision when one animal's time is up.

**Nothing is timed for the viewer** (the owner's rule for every scene, `docs/AQUARIUM_NEW_SCENE.md`). The windows are asked once, at the start, for one thing: which coral a group lives at (as brain.py does for every resident). Nothing an animal decides afterwards knows where the TVs are.
After that a colony goes in because a hunter that it can see comes nearer than it likes. No director, no turns: how many go in on one pass comes out of where the hunter swims.
The "startle" event (programme.py), a fright with no cause, no longer picks a cloud that lives by corals.

**A scene without the sizes** has no colonies: nothing here acts, and the animals live as before (tested to the byte).

| Who | What it does | Known, or a guess |
|---|---|---|
| dascyllus: a colony to one branching head; chromis: a group to as many as four heads that stand together | hovers over it; at a fright (below) every fish dives to a place of its own among the branch tips; they come out one at a time, the bold ones first; now and then one drops in by itself | One head and withdrawing together: *D. aruanus*, groups of 3 to 24 [hansen]. Times (first out after 14 to 26 s, all out 45 to 100 s later) and the single visits: GUESS |
| what sends a colony in | a hunter that it can see, nearer to its corals than 0.5 to 1.3 reaction distances (chromis 0.6 to 1.6 m, dascyllus 0.4 to 1.0 m): each colony its own, new after every pass, and not twice in 10 minutes. Single fish bolt by themselves from a cruising hunter only at 0.4 of their usual distance, from a charging one (over 1.2 m/s) at all of it | *D. aruanus* goes into its coral at a predator's approach, more so when it is near [coates]. Damselfish (*Chromis multilineata*, *Stegastes partitus*) never started from a predator's cruising speed, only from its attack speed; what neighbours did made no difference [looming]. The distances: GUESS |
| parrotfish | from boulder to boulder (massive, brain, encrusting), head down, a run of 2 + Poisson(5.3) bites, sometimes two runs on one | Runs of 6.3 bites: [parrot] in `individual-behaviour.md`. *Chlorurus spilurus* among those that bite massive *Porites*: [huertas], search summary only |
| moon wrasse | one or two trail a parrotfish for 25 to 80 s and peck where it has fed | GUESS for *T. lunare*. Its relative *T. noronhanum* does it with parrotfish [noronha], search summary only |
| snappers, sweetlips, grouper | rest under a table coral or an undercut (feature kind `ledge`), most near the edge, nose to the current; they shuffle along now and then; snappers slip a little forward, back or aside every few seconds (GUESS) | [kerry], read. Under the lip at midday: *Lutjanus carponotatus* 96%, *L. russelli* 100%, sweetlips 89%, large grouper 60% (40% deep); *L. gibbus* only 13%. 13.6 large fish to a table, 28 min a stay |
| grouper | comes out every 2 to 4 minutes, on the side with most open water, looks one way, then the other, and goes back; a damsel colony next to it dives, at most once in 10 minutes | GUESS |
| angelfish, bannerfish | go round a coral within their range, 4 to 9 places of the eight round it, stop and look in; the mate comes along; the angelfish picks at sponges, soft and massive corals (2 to 4 pecks), the bannerfish does not | *P. imperator* feeds mostly on sponge [angel], search summary only. The going round: GUESS |
| dascyllus | one rushes half a metre at a grazer (parrotfish, surgeonfish, wrasse, angelfish, bannerfish) that comes to its coral, and the grazer moves on; a colony no more than once in 4 to 10 minutes | *D. aruanus* highly aggressive to other fish [rush], search summary only. How often: GUESS, kept mild |
| cleaner wrasses | their station is beside the top of a big massive, brain, finger or fire coral | GUESS which coral; a fixed station is well known |
| everybody but the clownfish | no goal lies within the tentacles of an anemone (`keep_off`) | clownfish alone live there |

## Outings: the reef's own fish come close to the glass

24 Dec 2026. The owner: "why dont the fish sometimes swim closer to the screen?" Those that live here stayed over their corals, 2 to 7 m in. Now each free swimmer
now and then goes further afield (`Brain._on_an_outing`, numbers `OUTING_*` in brain.py, all GUESS): about every 100 s, for 20 to 40 s, up to 2.5 times its usual range, a little higher,
in longer and straighter runs, and then home. It does not know where the glass is: some outings go to the front, some to the back. Nearest approach in a simulated run, before and after: parrotfish 1.6 and
0.7 m, wrasse 2.7 and 0.9, grouper 7.3 and 1.1, surgeonfish 2.8 and 1.2, angelfish 1.4 and 0.95, bannerfish 2.8 and 1.5. No jumps; the step takes as long as before. Visitors: `schools.md`, "How near".

## Start-up

The places are worked out when the world starts, 3 to 4 s of processor time in all (2.7 before the corals were places). `terrain.clear` with pairs (`a` and `b` both (n, 3)) looks at n ways, with `a[:, None]` at n x n:
that one slip had cost 3 s.

## Finding a mouthful

The animals' distance grid has a coral as a ball of 0.78 of its radius, 12.5 cm to a cell, so a mouth put on *its* surface is inside the coral. Measured on the meshes, a massive or
brain coral is an ellipsoid: middle at 0.45 of its height, 0.93 of its radius wide, 0.57 of its height up and down. Mouths go there. The same 0.78 helps the damsels: against
the ball they are among the branch tips.

## Looking at it

`wip/life/tools/`: `measure.py` counts what is seen to be about a coral; `clip.py` draws one real window on the processor, with the corals' own meshes; `drops.py` lists every drop, and whether the hunter was in the picture.

## Sources

[hansen] Hansen, Morrell & Ward 2016, Behav Ecol 27:939 (abstract, search summary) | [coates] Coates 1980, Z Tierpsychol 52:347 (abstract, search summary) | [looming] 2026, PLOS One, pone.0346465, read by a summariser | [kerry] Kerry 2015, thesis, James Cook University, chapters 2 and 3, tables 3.1 and 3.2
https://researchonline.jcu.edu.au/45254/1/45254-kerry-2015-thesis.pdf | [huertas] Huertas et al. 2021 https://pmc.ncbi.nlm.nih.gov/articles/PMC8428567 | [noronha]
https://www.cambridge.org/core/services/aop-cambridge-core/content/view/S0025315416001041
[angel] MEPS 672:123, 2021, search summary | [rush] MEPS, article meps13167, search summary
A search summary also said that moon wrasses at Orpheus Island feed up to three times faster behind parrotfish. The page it seemed to come from says no such thing: don't use it.
