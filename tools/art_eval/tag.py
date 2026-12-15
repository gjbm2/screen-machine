"""Variety (owner, 14 Dec): each night's eight pictures tagged once, fresh, on four lines; the counts are the set's
spread. Broad checks, never targets.

    python tools/art_eval/tag.py <out.json> <run folder> [<run folder> ...]
"""
import collections, concurrent.futures as cf, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from review import MODEL, OpenAI, cost, load, spend  # noqa: E402

LINES = {
    "manner": ["photographic", "painted or drawn", "object or installation", "abstract"],
    "subject": ["people", "places, land or weather", "rooms or buildings", "objects", "pattern or colour"],
    "mood": ["funny or delightful", "beautiful", "quiet or tender", "dark or unsettling", "grand or dramatic", "festive or cosy"],
    "content": ["political or social", "about the day's occasion", "pure looking"],
}
SCHEMA = {"type": "object", "additionalProperties": False, "required": list(LINES) + ["gist"],
          "properties": {**{k: {"type": "string", "enum": v} for k, v in LINES.items()}, "gist": {"type": "string"}}}
SYSTEM = ("You are shown one day's body of work for a room's two screens: eight pictures, described as commissioned. "
          "Put it on each line where it mostly sits, and give its gist in at most twelve plain words.")


def tag(client, it):
    text = "\n".join(f"{k + 1}. {p}" for k, p in enumerate(it["pictures"]))
    r = client.responses.create(model=MODEL, reasoning={"effort": "low"}, instructions=SYSTEM, input=text,
                                text={"format": {"type": "json_schema", "name": "tags", "schema": SCHEMA, "strict": True}})
    spend(r)
    return {"id": it["id"], **json.loads(r.output_text)}


def main(out_path, *paths):
    client = OpenAI()
    result = {}
    for p in paths:
        items = [it for it in load(p) if it["pictures"]]
        with cf.ThreadPoolExecutor(6) as ex:
            tags = list(ex.map(lambda it: tag(client, it), items))
        counts = {k: collections.Counter(t[k] for t in tags) for k in LINES}
        result[os.path.basename(p.rstrip("/"))] = {"tags": tags, "counts": counts}
        print(f"== {p} ({len(tags)} nights)")
        for k in LINES:
            print(f"  {k:8}", ", ".join(f"{v} {n}" for v, n in counts[k].most_common()))
        for t in tags:
            print("   ", t["id"].split(":")[-1], "|", t["gist"])
    json.dump(result, open(out_path, "w"), indent=1, ensure_ascii=False)
    print("spend:", cost())


if __name__ == "__main__":
    main(*sys.argv[1:])
