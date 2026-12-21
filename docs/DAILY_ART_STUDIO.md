# The daily art studio: how the day's art is developed, how we judge it, and what we learned

The owner's brief (10 Dec 2026): *increase the subtlety and sophistication of our themes ... commission provocative,
intelligent, interesting ART that makes people think, feel, respond ... generate genuinely interesting works
autonomically.* This document covers how the studio works now, how it got there, how it is evaluated, the results,
and the lessons that apply beyond it. The evaluation's commands are in `tools/art_eval/README.md`.

Dates are December 2026. The live system was first tested 11–14 Dec; the eval and fixes ran 14–15 Dec.

## 1. What runs each night (v4, live from 03:00 on 15 Dec)

All of it is ordinary scheduler steps in the cloud schedule's `Develop_work` event; there is no bespoke code. The
tracked copy of the schedule is `routes/scheduler/scripts/_cloud-studio.json`. The live schedule is state in
`routes/scheduler/cloud.json`, and is not in git.

```
date ─► seed (the usual inspiration step: the day's occasion or idea, unchanged)
     ─► research: twelve particulars of the seed (studio_research)
     ─► the six obvious responses, listed and forbidden (studio_obvious)
     ─► six artists, each alone (studio_way_in), each dealt:
           a move      (10, rotated by day: "from the side", "its aftermath", "take it too literally", ...)
           a register  (7, rotated by day: funny, beautiful, tender, strange, exuberant, dark, grand)
           their own recent work, and what the room has hung lately ("nothing like these")
     ─► two visitors of opposite temperament respond to each (studio_visit)
     ─► each artist revises once (studio_revise): title, the work, its medium
     ─► blind vote: four kinds of visitor, each on two makers' models (studio_vote; tasks studio, studio_b)
           "stays" (still looking on the tenth glance) and "argue" each count 1
           last two nights' winning artists sit out; a register that won either of them loses 3 votes
     ─► the winner's eight picture prompts (studio_fabricate) ─► Make_day (generation, unchanged)
     ─► the label for the e-ink tag: title ≤ 28 characters, card ≤ 120 (day_label)
```

| Piece | Where |
|---|---|
| Prompts | `routes/data/reasoners/studio_*.txt.j2`, `day_label.txt.j2`. They are re-read when changed, with no restart. |
| Models | `config/llm.yaml`: `studio` (gemini-3.8-flash, thinking) and `studio_b` (gpt-6-luna, the second vote) |
| Artists, moves, visitors, voters, registers | Cloud schedule variables (`studio_artists`, `studio_moves`, `studio_registers`, ...): plain lists of text. A stored variable wins over the schedule's default. |
| Memory between nights | `studio_hung` (date → artist: title), `studio_moods` (date → register), `studio_bank` (every proposal, by date, artist, title) |
| Fallback | If the studio yields no full set, the usual process (`Develop_theme`, `Commission_day`) makes the day's art. A 04:15 `Studio_check` starts it if nothing has begun. |
| Undo to the pre-studio process | `PUT routes/scheduler/cloud.schedule.before-studio.json` to `/api/schedulers/cloud/schedule/0` |
| Cost | About 37 model calls a night, all on cheap models (Gemini Flash and gpt-6-luna). It takes about 3 minutes before picture-making. |

The six artists: Painter of rooms, Photographer of people (added 15 Dec), Satirist, Maker of wrong objects, Walker of
land, Colourist. Each is a short practice with named lineages (e.g. "the line of Magritte, Meret Oppenheim, Cornell,
Erwin Wurm, Cornelia Parker"), a starting point and a temperament.

## 2. How it got here

**Shapes tried and dropped (10 Dec), all dry-run on real seeds:**
- **A committee** of four voices plus a chair, debating a thesis. It converged: all four reached for the same
  photography, and the seat arguing for manner lost every night. The owner also said I had leaned too hard on
  "argument": argument is one register among several, not the point.
- **A single curator** choosing among artists. It had a type, deadpan object photography, and it passed over the
  funniest and most humane piece.
- **One studio visitor.** Every revision came back harsher and more "visceral". Two visitors of opposite temperament
  fixed this, and artists began refusing notes.

**Prior art (a subagent's survey, mostly from abstracts; leads, not settled findings):**
- **Discussion narrows; personas widen.** In multi-agent studies the originality gain came from role-play, and adding
  discussion lowered it. People working alone and then pooled beat interacting groups in 18 of 22 classic
  brainstorming experiments.
- **The model that generates is a poor editor.** LLM idea-ranking agreed with humans about as often as chance.
- **Closed loops drift to the generic.** Botto was criticised for narrowing toward "painterly slickness".
- **Variety must be forced by structure.** That means named axes, assigned constraints and random inputs; asking for
  "more ideas" gives repeats.
- **Looking at drafts improves fidelity to the idea, not interest.**
- **Human daily practice is volume, then someone else picks.** The Telegraph's Matt draws six roughs per cartoon, and
  the New Yorker's Françoise Mouly keeps rejects as "building blocks".

**Picture trial (10 Dec, about two dozen images, not shown on the screens):**
- **Most of the loss is words → prompts.** A chalk painting came out as photographs, and an oxygen tube became a
  hose.
- **Blind readings of finished pictures are reliable.** A model describing a picture cold was accurate.
- **"Does it meet the intent?" checks are mush.** They answered "partly" twelve times out of twelve.
- **Rewrite-to-checklist loops raise scores and worsen pictures.** Every listed item got crammed into every frame.
- **Views of one object derived from a master picture (Adapt workflow) work.** This is not yet built in.

**The studio went live on 11 Dec** (commit 56d701861). The owner had said "let's try it for a few days" and asked for
it "through the scheduler machinery". It needed two small DSL extensions: a `reason` step may name a `task` (which
model answers), and a `generate` step's `workflow` may be a template.

**14 Dec: the owner saw the problem first.** "Three days in a row of fairly dryly earnest studio photographs of physical
abstract installations ... coincidence, or a sign that your logic isn't doing what it ought to be?" One artist (Maker
of wrong objects) had won three of four nights. I had been building on reasoning, never on measured outcomes, and the
owner required an end-to-end eval before any further change (§3).

## 3. The evaluation

**Principles, set by the owner:**
- Judge the system's output **as a set over time**: is the range compelling, varied, engaging, enticing?
- The **inspiration is part of the system**, so runs start from dates alone. Feeding in seeds would beg the question.
- **Process and outcomes** must both be acceptable.
- Proportions (manner, subject, mood, political content) are **broad distribution checks, never targets** or fixed
  rhythms such as "one funny night a week".
- **No images are needed** to judge the development machinery. Picture quality is a separate eval, not yet built.
- The reviewer's adjectives are directional ("arresting, visually excellent, intelligent, provocative"), not a scorecard.
- **Independent judging** means a frontier model, properly prompted, in a fresh context, unlabelled. It need not be a
  different model family.
- **Keep it minimal.**

**Evaluation research it rests on:**
- Amabile's Consensual Assessment Technique: independent experts, no criteria given, relative judgement, and
  reliability shown by agreement.
- LLM judges are weak and phrasing-sensitive on creative quality; side-by-side comparison helps.
- AI output homogenises, and judges are worst at judging variety, so spread is counted, not judged.
- Silvia: interest needs novelty or complexity plus the sense that the viewer can grasp it.
- Arts Council England's Quality Metrics vocabulary: captivation, distinctiveness, challenge, rigour, risk,
  originality, excellence.

Sources: [CAT review](https://knowledge.lancashire.ac.uk/id/eprint/28402/1/28402%20CsehJeffries_A%20scattered%20CAT%20A%20critical%20evaluation%20of%20the%20Consensual%20Assessment%20Technique%20for%20creativity%20research.pdf) ·
[Art or Artifice?](https://arxiv.org/abs/2309.14556) · [Rethinking creativity evaluation](https://arxiv.org/pdf/2508.05470) ·
[Judges with juries](https://arxiv.org/pdf/2404.18796) · [Homogenization](https://arxiv.org/html/2402.01536v2) ·
[Silvia on interest](https://mason.gmu.edu/~tkashdan/publications/silvia%20kashdan%20compass%202009.pdf) ·
[Quality Metrics](https://artscouncil.org.uk/quality-metrics-pilot)

**The four pieces** (`tools/art_eval/`):
1. **Night generator** (`run_day.py`, `run_set.py`). It runs the real schedule in the scheduler simulator from a date,
   with real model calls and pictures stubbed out, carrying memory from night to night. Every step's input and output
   is recorded.
2. **Tagger** (`tag.py`). Each night goes on four lines (manner, subject, mood, content) plus a gist; the counts give
   the spread.
3. **Reviewer** (`review.py`), on gpt-6.3-astra. Nights are shown unlabelled in shuffled groups of four, with no
   criteria, and the reviewer writes in its own words and ranks the group. The score is mean place: 0 is always first,
   1 always last. A second pass checks agreement.
4. **Trust gate, run first.** The reviewer must rank real work of settled standing above competent-ordinary work,
   written in our brief format (`reference_pack*.json`).

**Gate results:**

| Pack | Agreement between passes | Real beats ordinary | Notes |
|---|---|---|---|
| 1: eight well-known series (Parr, Sugimoto, Fischli & Weiss, Rego, ...) | 0.89 | 0.99 | It named all eight, so this may be reputation |
| 2: twelve lesser-known (Shafran, Arnatt, Anna Fox, Killip, Hanzlová, ...) | 0.94 | 0.98 | It named 11 of 12 |

In the second pack the reviewer still put a named, respected series (Anna Fox) below two ordinary sets, because the
brief had pre-settled its jokes. The single unnamed work outranked every ordinary set. **Conclusion: trust it for
relative, unlabelled comparison of our versions, not as an absolute score.** A clean "unknown work" test isn't
possible: a frontier model knows almost all real art.

## 4. Results

**Old process against the studio** (20 nights each, 15 Dec–3 Jan, each making its own seeds; 2 passes):
- **The studio is far better on the reviewer:** mean place 0.26 against 0.75, and all of the top 12 nights were the
  studio's. The two passes agreed at 0.83.
- **The reviewer's language** for the old process: "illustration", "pretty". For the studio: "beautiful", "funny",
  "moving".
- **The old process** produces grand fantasy illustration: brass flying machines, celestial looms, ghosts in libraries.
- **But the studio was narrow:**
  - people in 1 of 20 nights;
  - dark or unsettling in 12, funny in 1;
  - no abstract work;
  - peat and drainage three times, empty rooms four times;
  - the Satirist won once and the Colourist never.

**Diagnosis:**
- **People:** only one artist depicted people, and the materials note steered artists away from them ("places,
  rooms, objects, ...; hands come out badly").
- **Gloom:** nothing dealt a mood. The visitors pushed work harder, and "provocative" read as "dark".
- **Repeats:** artists saw only their own past titles, not what the room had hung, and nothing stopped a repeat winner.
- **Vote weighting:** "stays" counted ten times "argue", which favoured quiet object pieces.

**Fixes, iterated over three 6-night chains each** (18 nights; 1 review pass of 2 rounds, so noisier):

| | Old studio | v2 | v3 | v4 (live) |
|---|---|---|---|---|
| Change | — | sixth artist (people); registers dealt; visitors hold the register and never push darker; room's recent hangs shown; equal vote weights; two-night sit-out | painter back to rooms; people observed, not acted; the idea must keep inventing across eight pictures | a register that won either of the last two nights loses 3 votes |
| Nights with people | 1/20 | 11/18 | 9/18 | 8/18 |
| Dark nights | 12/20 | 6/18 | 9/18 | 6/18 |
| Funny nights | 1/20 | 5/18 | 1/18 | 2/18 |
| Political or social | 3/20 | 6/18 | 5/18 | 5/18 |
| Winning artists | 4 (7/6/6/1) | 6 | 6 | 5 (3–4 each) |
| Reviewer's mean place (lower is better) | 0.44 vs v2; 0.37 vs v2 and v3 | 0.57; 0.63 | 0.52; 0.50 vs v4 | 0.50 vs v3 |

**What the v2–v4 numbers show:**
- **The sit-out is not what cost quality.** It overruled the vote on only 4 of 36 nights.
- **The vote itself prefers dark.** Dark is dealt to 1 artist in 7 each night yet won 12 of 36 nights in v2–v3, while
  Beautiful and Exuberant won once each. The v4 penalty spreads winners over all seven registers.
- **The reviewer faulted the weakest nights for:**
  - acted scenes ("everybody's been directed to act");
  - incurious portraits, where a prop did the work of making someone particular;
  - one device repeated eight times ("spends practically all its invention on the first encounter").

**The open trade-off.** The reviewer still places the old studio's narrow, oblique nights a little ahead of v4
(0.37 against 0.50). This may be its taste: it judges nights one at a time, while range is a property of the set.
Spread was the failure being fixed, and v4 fixes it at a modest cost.

**Still weak or not built:**
- Funny nights are rare, and the Colourist seldom wins.
- Picture-stage eval: words → prompts loses the idea (§2), and nothing measures that yet.
- Overproduction with an edit against the artist's stated intent.
- Fact-checking of the research notes. The e-ink card's fact comes from them.
- `studio_bank` grows by six entries a night, uncapped.

## 5. Lessons for other work

1. **Build the eval before the system,** and agree its criteria with the owner first. The first studio was reasoned
   into existence and failed on its first real week. A dozen measured nights would have shown it in an hour.
2. **Generate the input too.** If upstream steps (here, the seed) belong to the system, the eval starts before them.
3. **Judge sets, not items.** Range, repetition and dominance only show across many outputs, and item-level judges
   miss them. Count the spread with tags and judge quality relatively.
4. **Test the judge before trusting it,** against known-good and known-ordinary material, and with a second pass for
   agreement. Expect it to recognise famous work, and read what it says as well as its scores.
5. **Variety must be engineered.** Deal constraints (moves, registers), show the history, and rotate winners. Free
   choice converges, and so do committees.
6. **Discussion narrows; independent proposals widen.** Keep critique to one round, from opposed temperaments, and
   protect the brief's register from being pushed darker or "braver".
7. **Model selectors have a taste,** here for dark, quiet and oblique work. Measure what selection does to the
   distribution and correct for it, as the v4 penalty does, rather than trusting the vote.
8. **Iterate in small, cheap, parallel batches.** Three 6-night chains (about 25 minutes) gave enough signal per
   iteration.
9. **Budget the judge.** The reviewer (gpt-6.3-astra, about $8 in and $40 out per million tokens) is the only
   expensive part: about $1.1–1.7 per 18–40-night review at one pass of two rounds. The makers cost pennies. Record
   spend as you go; `review.py` and `tag.py` now print it.

**How to work here (the owner's rulings from these sessions):**
- Never start an hour-long run or eval without agreeing it first.
- Replies under 300 words, and plain.
- Ask one decision at a time, with what changes, the cost, the risk and the undo.
- Never propose the owner as the taste signal ("the point isn't to adapt to my taste").
- Research before inventing frameworks.
