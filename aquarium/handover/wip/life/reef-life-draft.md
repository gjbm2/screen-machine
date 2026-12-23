# Reef life: animals that live with the corals

23 Dec 2026, PC22. The owner: "shouldn't more of the sealife engage with the anemones and other coral features?"
Code: `aquarium/service/world/features.py`, called from `brain.py` (search it for `features.`). Test: `service/tests/test_features.py`.

## How it works

`reef.json` gives each coral its foot (`at`), the way it grows (`up`), its `radius` and `height` in metres (`tools/layout.py`). `Colonies` reads them. At the start each
group that lives by corals chooses its own from those a window really shows (in the frame, no rock before them, 1.1 to 6 m behind the glass), the windows taking turns. So a new
layout needs no change here. Everything about places is worked out then; later there is only a small decision when one animal's time is up.

**A scene without the sizes** has no colonies: nothing here acts, and the animals live as before (tested to the byte).

| Who | What it does | Known, or a guess |
|---|---|---|
| dascyllus: a colony to one branching head; chromis: a group to as many as four heads that stand together | hovers over it; at a fright every fish dives to a place of its own among the branch tips; they come out one at a time, the bold ones first; now and then one drops in by itself | One head and withdrawing together: *D. aruanus*, groups of 3 to 24 [hansen]. Times (first out after 14 to 26 s, all out 45 to 100 s later) and the single visits: GUESS |
| parrotfish | from boulder to boulder (massive, brain, encrusting), head down, a run of 2 + Poisson(5.3) bites, sometimes two runs on one | Runs of 6.3 bites: [parrot] in `individual-behaviour.md`. *Chlorurus spilurus* among those that bite massive *Porites*: [huertas], search summary only |
| moon wrasse | one or two trail a parrotfish for 25 to 80 s and peck where it has fed | GUESS for *T. lunare*. Its relative *T. noronhanum* does it with parrotfish [noronha], search summary only |
| snappers, sweetlips, grouper | rest under a table coral or an undercut (feature kind `ledge`), most near the edge, nose to the current; they shuffle along now and then | [kerry], read. Under the lip at midday: *Lutjanus carponotatus* 96%, *L. russelli* 100%, sweetlips 89%, large grouper 60% (40% deep); *L. gibbus* only 13%. 13.6 large fish to a table, 28 min a stay |
| grouper | comes out every 2 to 4 minutes, looks one way, then the other, and goes back; a damsel colony next to it dives, at most once in 10 minutes | GUESS |

## Finding a mouthful

The animals' distance grid has a coral as a ball of 0.78 of its radius, 12.5 cm to a cell, so a mouth put on *its* surface is inside the coral. Measured on the meshes, a massive or
brain coral is an ellipsoid: middle at 0.45 of its height, 0.93 of its radius wide, 0.57 of its height up and down. Mouths go there. The same 0.78 helps the damsels: against
the ball they are among the branch tips.

## Looking at it

`aquarium/tools/reef_life.py`: `measure` counts what is seen to be about a coral; `clip` draws one real window on the processor, with the corals' own meshes.

## Sources

[hansen] Hansen, Morrell & Ward 2016, Behav Ecol 27:939 (abstract, search summary) | [kerry] Kerry 2015, thesis, James Cook University, chapters 2 and 3, tables 3.1 and 3.2
https://researchonline.jcu.edu.au/45254/1/45254-kerry-2015-thesis.pdf | [huertas] Huertas et al. 2021 https://pmc.ncbi.nlm.nih.gov/articles/PMC8428567 | [noronha]
https://www.cambridge.org/core/services/aop-cambridge-core/content/view/S0025315416001041
A search summary also said that moon wrasses at Orpheus Island feed up to three times faster behind parrotfish. The page it seemed to come from says no such thing: don't use it.
