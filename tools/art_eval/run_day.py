"""One simulated night of the art process, end to end, from nothing but the date (owner, 14 Dec: "you need an e2e eval
framework before you even start ... the inspiration is not a given, it is part of the system").

The real cloud schedule runs in the scheduler simulator (tests/unit/scheduler_sim.py: the real loop and handlers on a
simulated clock, state in a temp folder, nothing live read or written). The 03:00 trigger fires, the seed is devised,
and every reasoning step is the real model call; generate / animate are recorded, not done, and the picture selector
(which needs pictures) is stood in for. Every model call's input and output is recorded: the process, not only the
result. The night's variables are handed on to the next night (run_set.py), so the set has the system's own memory.

    python tools/art_eval/run_day.py <schedule.json> <YYYY-MM-DD> <state_in.json|-> <out_dir>
"""
import datetime, json, os, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests", "unit"))
import pytest                                           # noqa: E402
import routes.openai as ro                              # noqa: E402
import routes.scheduler as sch                          # noqa: E402
real_reason = sch.handle_reason
from scheduler_sim import Sim                           # noqa: E402

BASE = {"ring_n": 8, "ring_step_min": 30, "ring_day_starts": "07:00", "ring_screens": 2, "replay_turn_s": 15,
        "animation_on": False, "north_uses": "B", "south_uses": "A",
        "history_var": [], "inspiration_history": []}      # a cold start: no past days, but the lists exist


def main(schedule_path, day, state_in, out_dir):
    schedule = json.load(open(schedule_path))
    schedule = schedule.get("schedule_stack", [schedule])[-1] if "triggers" not in schedule else schedule
    state = json.load(open(state_in)) if state_in != "-" else dict(BASE)
    y, m, d = (int(x) for x in day.split("-"))
    mp = pytest.MonkeyPatch(); tmp = tempfile.mkdtemp(prefix="art_eval_")
    sim = Sim(mp, tmp, start=datetime.datetime(y, m, d, 2, 59, 30),
              destinations={"cloud": ["drawing-room"], "north": ["drawing-room"], "south": ["drawing-room"]})
    calls, now_step = [], {}
    real_prompt = ro.openai_prompt

    def prompt(user_prompt, *a, **k):
        t = time.time(); err = None
        try:
            r = real_prompt(user_prompt, *a, **k)
        except Exception as e:                          # recorded, then raised as the schedule would meet it
            err = repr(e); raise
        finally:
            calls.append({"step": now_step.get("reasoner"), "task": k.get("task", "prompt"), "input": user_prompt,
                          "output": None if err else r, "error": err, "seconds": round(time.time() - t, 1)})
        return r

    def reason(instruction, context, now, output, dest):
        name = instruction.get("reasoner", "")
        if name == "set_selector":                      # needs the pictures: the first take of each
            n = int(context["vars"].get("ring_n", 8))
            if instruction.get("output_list"): context["vars"][instruction["output_list"]] = ["0"] * n
            for v in instruction.get("output_vars", []): context["vars"][v] = "0"
            return False
        now_step["reasoner"] = name
        return real_reason(instruction, context, now, output, dest)

    mp.setattr(ro, "openai_prompt", prompt); mp.setattr(sch, "handle_reason", reason)
    sim.install("cloud", schedule, state)
    t0 = time.time(); sim.run(minutes=12)
    v = sim.vars("cloud")
    gens = [{k: a[3].get(k) for k in ("workflow", "refiner")} | {"prompt": (a[3].get("input") or {}).get("prompt")}
            for a in sim.actions if a[2] == "generate"]
    keep = ("inspiration", "a_theme", "b_theme", "style", "guidance", "day_prompts", "day_workflow", "day_theme_text")
    out = {"day": day, "schedule": os.path.basename(schedule_path), "seconds": round(time.time() - t0),
           "vars": {k: v.get(k) for k in v if k in keep or k.startswith("studio_") or k.startswith("art_")},
           "calls": calls, "generate": gens,
           "log": [l for l in sim.log("cloud") if "**" in l or "Studio" in l or "rror" in l or "ailed" in l]}
    os.makedirs(out_dir, exist_ok=True)
    json.dump(out, open(os.path.join(out_dir, f"day-{day}.json"), "w"), indent=1, ensure_ascii=False, default=str)
    json.dump({k: x for k, x in v.items() if not k.startswith("_") or k == "_prev_prompts"},
              open(os.path.join(out_dir, "state.json"), "w"), ensure_ascii=False, default=str)
    mp.undo()
    print(day, "| seed:", str(v.get("inspiration"))[:90], "| calls:", len(calls), "| generate steps:", len(gens),
          "| failed calls:", sum(1 for c in calls if c["error"]), "|", out["seconds"], "s", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:5])
