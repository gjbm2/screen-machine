# Schools and predators

Stopped 23 Dec 2026, 18:36, **unfinished**. Model and sources: `research_notes/Aquarium animal motion/model.md`.

**State:** the running code still has the old shoals on planned curves (`service/world/streams.py`). The new work is only in `wip/schools/`; nothing there is wired in or tested in the repo.

## What is in `wip/schools/`
- Whole files: `school.py` (new), and its versions of `streams, sim, programme, brain`.
- Patches: `streams, sim, programme, brain`, made against commit 6f2c1dcb. `brain.py` has changed since for the fish motion: **merge that one by hand, never copy the whole file over**. Use `patch --dry-run` first on the others.
- Film and measuring scripts. Some still hold laptop scratch paths.
- It had just filmed fusiliers and trevally from above in its own copy. No measured results were recorded.

## The model
One school rule with a length and two dials (cloud, school, mill). Four danger states: calm, alert, escape, rest. Fish flee the hunter's body and copy their neighbours. Split, hole, fountain and re-forming should come out of that and not be scripted. Clouds dive into the coral.

## Open bug in the running code: a visit has no time limit
`streams.py` about line 153; `programme.py` line 34 resets `quiet_from`. Measured: one fusilier pass lasted 1449 s instead of 40 to 55 s and blocked every other visit; a surgeonfish pass was still on after 2013 s; 1 of 11 shark visits never finished.
Proposed fix: use `Pass.started`; after about 1.5 x route length / pace, stop pulling `s` back, send stragglers to the exit and hide them when unseen; stop counting a pass in `quiet_from` once 90% have left; test a few hundred visits.

## Next
Fix the visit bug first (it stands alone). Then `school.py`, `streams`, `sim`, `programme`, and `brain` by hand, using the interface listed in `single-fish.md`. Test, film, watch.

The owner: there is a lot of prior art on how a predator scatters a school and how it re-forms, and on different schooling patterns; do not reinvent it.
