# art_eval: the daily art's end-to-end evaluation

This folder has the commands and files. The design, the results and the lessons are in `docs/DAILY_ART_STUDIO.md`
(§3–§5). Agree any long run with the owner before starting it.

## What it does

It runs whole nights of the art process from nothing but the date, using the real schedule in the scheduler simulator
with real model calls and pictures stubbed out. It then judges the nights as a set: spread by tag counts, quality by
an unlabelled frontier-model reviewer that has first passed a trust gate.

## Commands

From the repo root, with `.venv/bin/python`.

```
# one night, or a chain of nights carrying memory (state.json) from one to the next
python tools/art_eval/run_day.py <schedule.json> <YYYY-MM-DD> <state_in.json|-> <out_dir>
python tools/art_eval/run_set.py <name> <schedule.json> <first YYYY-MM-DD> <nights>     # → runs/<name>/

# spread: each night tagged on manner, subject, mood and content, plus a gist; prints the counts
python tools/art_eval/tag.py runs/tags-x.json runs/<name> [runs/<other> ...]

# quality: unlabelled, shuffled groups of 4, ranked; prints mean place (0 = best), agreement and spend
python tools/art_eval/review.py runs/review-x.json runs/<a> runs/<b>
AE_PASSES=1 AE_ROUNDS=2 python tools/art_eval/review.py ...      # cheaper: about half the cost per item

# trust gate: run first with a new reviewer, model or prompt
python tools/art_eval/review.py runs/gate.json tools/art_eval/reference_pack.json      # well-known real vs ordinary
python tools/art_eval/review.py runs/gate2.json tools/art_eval/reference_pack_2.json   # lesser-known real vs ordinary
```

Schedules:
- `routes/scheduler/scripts/_cloud-studio.json` is the live studio's tracked copy.
- `routes/scheduler/cloud.schedule.before-studio.json` is the old process.
- To test a variant, build a modified copy in a scratch folder and pass its path. Nothing live is read or written.

## Timing and cost (Dec 2026)

- **A studio night** takes about 37 calls on cheap models (Gemini Flash and gpt-6-luna), about 2.5–3.5 minutes. Nights
  in a chain run in order; separate chains can run side by side. Three 6-night chains take about 25 minutes.
- **The old process** takes 3 calls a night.
- **Tagging** costs about $0.01 a night on gpt-6.3-astra at low effort.
- **Review** on gpt-6.3-astra ($8 in / $40 out per million tokens):
  - one pass of 2 rounds over 36–56 nights: $1.1–1.7;
  - the full 2 passes of 4 rounds: roughly 4× that.

  The OpenAI credit is small, so prefer one pass for iteration and two passes for a decision.

## Files

| File | What |
|---|---|
| `run_day.py`, `run_set.py` | Night generator: every model call's input and output is kept in `runs/<name>/day-*.json` |
| `tag.py` | The spread tagger (lines in `LINES`) |
| `review.py` | The reviewer (`SYSTEM` prompt, model, effort; `AE_PASSES`, `AE_ROUNDS`, `AE_EFFORT`) |
| `reference_pack.json`, `reference_pack_2.json` | Gate material: real series of settled standing and competent-ordinary sets, as eight picture briefs each; `source` is never shown |
| `runs/` | Outputs, not in git. The 14–15 Dec runs (usual, studio, v2–v4) live on PC22 |

Reading results: the reviewer is trustworthy for **relative** comparison of versions reviewed together, not as an
absolute score. A single-pass difference of under about 0.1 in mean place is noise.
