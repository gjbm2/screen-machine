"""The reviewer (owner, 14 Dec): a frontier model, fresh each call, compares days' bodies of work unlabelled, in small
shuffled groups, and says in its own words what each is; its rankings give an order. Two independent passes with
different shuffles show whether its judgement holds still.

    python tools/art_eval/review.py <out.json> <items.json> [<items.json> ...]

An items file is {"items": [{"id", "pictures": [...], "kind"?: ..., "source"?: ...}]} (reference_pack.json), or a
run folder made by run_set.py (each night's day_prompts become an item). Only the pictures are ever shown.
"""
import concurrent.futures as cf
import json, os, random, string, sys, time

from dotenv import load_dotenv

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv(os.path.join(ROOT, ".env"))
from openai import OpenAI  # noqa: E402

MODEL, EFFORT = "gpt-6.3-astra", os.environ.get("AE_EFFORT", "medium")
PASSES, ROUNDS, GROUP, WORKERS = int(os.environ.get("AE_PASSES", 2)), int(os.environ.get("AE_ROUNDS", 4)), 4, 4
PRICE = (8.0, 40.0)        # USD per 1M tokens in, out (incl. reasoning): gpt-6.3-astra standard, Dec 2026
USAGE = [0, 0]


def spend(r) -> None:
    """Add a response's tokens to the running total."""
    u = getattr(r, "usage", None)
    if u:
        USAGE[0] += u.input_tokens or 0
        USAGE[1] += u.output_tokens or 0


def cost() -> str:
    return f"{USAGE[0]} tokens in, {USAGE[1]} out, about ${(USAGE[0] * PRICE[0] + USAGE[1] * PRICE[1]) / 1e6:.2f}"

SYSTEM = """You are a critic with long experience of art, historical and contemporary, and no investment in any school.

A room has two large screens. Each day they show one body of work: eight pictures, shown slowly in turn, two at a time,
all day. The people in the room live with it and glance up many times a day.

You are shown several such days. Each is given only as its eight pictures, described as they were commissioned. Judge
each as art to live with for a day: what it is, what it does, whether it would repay looking. Write plainly, in your own
words, as to a friend whose judgement you respect. Do not be fair or kind: distinguish between them. Then rank them, from
the day you would most want on those screens to the one you would least. If you recognise any as an existing artist's
work, say whose."""

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["reviews", "ranking", "recognised"], "properties": {
    "reviews": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["day", "review"],
                "properties": {"day": {"type": "string"}, "review": {"type": "string"}}}},
    "ranking": {"type": "array", "items": {"type": "string"}, "description": "the days' letters, best first"},
    "recognised": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["day", "artist"],
                   "properties": {"day": {"type": "string"}, "artist": {"type": "string"}}}}}}


def load(path):
    if os.path.isdir(path):
        name = os.path.basename(path.rstrip("/"))
        out = []
        for f in sorted(os.listdir(path)):
            if f.startswith("day-") and f.endswith(".json"):
                d = json.load(open(os.path.join(path, f)))
                out.append({"id": f"{name}:{d['day']}", "kind": name, "pictures": list(d["vars"].get("day_prompts") or [])})
        return out
    return json.load(open(path))["items"]


def groups(items, rng):
    """ROUNDS shuffles of the items, each cut into groups of GROUP (a short last group topped up from the rest)."""
    out = []
    for _ in range(ROUNDS):
        order = items[:]; rng.shuffle(order)
        for i in range(0, len(order), GROUP):
            g = order[i:i + GROUP]
            if len(g) < GROUP:
                g += rng.sample([x for x in items if x not in g], min(GROUP - len(g), len(items) - len(g)))
            if len(g) > 1:
                out.append(g)
    return out


def ask(client, group):
    letters = string.ascii_uppercase[:len(group)]
    text = "\n\n".join(f"DAY {L}\n" + "\n".join(f"{k + 1}. {p}" for k, p in enumerate(it["pictures"])) for L, it in zip(letters, group))
    for attempt in range(3):
        try:
            r = client.responses.create(model=MODEL, reasoning={"effort": EFFORT}, instructions=SYSTEM, input=text,
                                        text={"format": {"type": "json_schema", "name": "review", "schema": SCHEMA, "strict": True}})
            spend(r)
            out = json.loads(r.output_text)
            rank = [x.strip().upper()[:1] for x in out["ranking"]]
            if sorted(rank) != sorted(letters):
                raise ValueError(f"ranking {rank}")
            by = dict(zip(letters, group))
            return {"group": [it["id"] for it in group], "ranking": [by[x]["id"] for x in rank],
                    "reviews": {by[v["day"].strip().upper()[:1]]["id"]: v["review"] for v in out["reviews"] if v["day"].strip().upper()[:1] in by},
                    "recognised": [{"id": by[v["day"].strip().upper()[:1]]["id"], "artist": v["artist"]} for v in out["recognised"]
                                   if v["day"].strip().upper()[:1] in by]}
        except Exception as e:
            err = repr(e); time.sleep(3)
    return {"group": [it["id"] for it in group], "error": err}


def scores(calls, ids):
    """Each item's mean place in its groups, 0 = always first, 1 = always last."""
    acc = {i: [] for i in ids}
    for c in calls:
        if "ranking" in c:
            n = len(c["ranking"])
            for p, i in enumerate(c["ranking"]):
                acc[i].append(p / (n - 1))
    return {i: (sum(v) / len(v) if v else None) for i, v in acc.items()}


def spearman(a, b):
    ks = [k for k in a if a[k] is not None and b.get(k) is not None]
    ra = {k: r for r, k in enumerate(sorted(ks, key=lambda k: a[k]))}; rb = {k: r for r, k in enumerate(sorted(ks, key=lambda k: b[k]))}
    n = len(ks)
    return 1 - 6 * sum((ra[k] - rb[k]) ** 2 for k in ks) / (n * (n * n - 1)) if n > 2 else None


def main(out_path, *paths):
    items = [it for p in paths for it in load(p)]
    ids = [it["id"] for it in items]
    client = OpenAI()
    result = {"model": MODEL, "effort": EFFORT, "items": {it["id"]: {k: it.get(k) for k in ("kind", "source")} for it in items}, "passes": []}
    for p in range(PASSES):
        gs = groups(items, random.Random(1000 + p))
        t = time.time()
        with cf.ThreadPoolExecutor(WORKERS) as ex:
            calls = list(ex.map(lambda g: ask(client, g), gs))
        result["passes"].append({"calls": calls, "scores": scores(calls, ids), "seconds": round(time.time() - t)})
        print(f"pass {p + 1}: {len(calls)} calls, {sum('error' in c for c in calls)} failed, {round(time.time() - t)} s", flush=True)
    s = [x["scores"] for x in result["passes"]]
    result["agreement"] = spearman(s[0], s[1]) if len(s) > 1 else None
    mean = {i: sum(x[i] for x in s if x[i] is not None) / max(1, sum(x[i] is not None for x in s)) for i in ids}
    result["mean"] = mean
    kinds = {it["kind"] for it in items if it.get("kind")}
    if {"real", "ordinary"} <= kinds:      # the reviewer's test: how often a real work beats an ordinary one
        named = {r["id"] for x in result["passes"] for c in x["calls"] for r in c.get("recognised", [])}
        result["named"] = sorted(named)
        unnamed = [mean[i] for i in ids if result["items"][i]["kind"] == "real" and i not in named]
        ordi_ = [mean[i] for i in ids if result["items"][i]["kind"] == "ordinary"]
        result["unnamed_real_beats_ordinary"] = (sum((r < o) + 0.5 * (r == o) for r in unnamed for o in ordi_) /
                                                 (len(unnamed) * len(ordi_))) if unnamed else None
        result["unnamed_real"] = len(unnamed)
        real = [mean[i] for i in ids if result["items"][i]["kind"] == "real"]
        ordi = [mean[i] for i in ids if result["items"][i]["kind"] == "ordinary"]
        result["real_beats_ordinary"] = sum((r < o) + 0.5 * (r == o) for r in real for o in ordi) / (len(real) * len(ordi))
    json.dump(result, open(out_path, "w"), indent=1, ensure_ascii=False)
    print("agreement between passes (Spearman):", None if result["agreement"] is None else round(result["agreement"], 2))
    if "real_beats_ordinary" in result:
        print("real beats ordinary:", round(result["real_beats_ordinary"], 2), "| real works it did not name:",
              result["unnamed_real"], "| those beat ordinary:", result["unnamed_real_beats_ordinary"] and round(result["unnamed_real_beats_ordinary"], 2))
    for i in sorted(ids, key=lambda i: mean[i]):
        print(f"  {mean[i]:.2f}  {i:6} {result['items'][i].get('kind') or '':9} {(result['items'][i].get('source') or '')[:60]}")
    rec = [r for x in result["passes"] for c in x["calls"] for r in c.get("recognised", [])]
    print("recognised:", sorted({(r["id"], r["artist"]) for r in rec}))
    print("spend:", cost())


if __name__ == "__main__":
    main(*sys.argv[1:])
