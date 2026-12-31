"""The median GPU ms per pass of cost.csv files (scene_still --cost), side by side, over the frames that drew the scene (GPU/Basepass > 0) after the first SKIP.
    python3 aquarium/handover/wip/terrarium/cost_read.py <renders>/unreal/A/cost.csv <renders>/unreal/B/cost.csv ..."""
import csv, sys, statistics as st
csv.field_size_limit(10**9)
SKIP = 20
def load(p):
    rows = list(csv.reader(open(p, errors="replace")))
    head = rows[0]; at = {n: i for i, n in enumerate(head)}
    def num(r, n):
        try: return float(r[at[n]])
        except (ValueError, IndexError, KeyError): return 0.0
    data = [r for r in rows[1:] if len(r) > 10 and num(r, "GPU/Basepass") > 0][SKIP:]
    return head, num, data
cols = {}
names = sys.argv[1:]
for p in names:
    head, num, data = load(p)
    g = sorted(x for r in data if (x := num(r, "GPUTime")))
    passes = {n[4:]: st.median([num(r, n) for r in data]) for n in head if n.startswith("GPU/")}
    passes["_GPUTime"] = st.median(g) if g else 0
    passes["_p90"] = g[int(.9 * len(g))] if g else 0
    passes["_frames"] = len(data)
    cols[p] = passes
keys = sorted({k for c in cols.values() for k in c}, key=lambda k: -max(c.get(k, 0) for c in cols.values()))
short = [p.rstrip("/").split("/")[-2][-22:] for p in names]
print(f"{'pass':34s}" + "".join(f"{s:>24s}" for s in short))
for k in keys:
    if max(c.get(k, 0) for c in cols.values()) >= 0.05:
        print(f"{k:34s}" + "".join(f"{cols[p].get(k, 0):24.2f}" for p in names))
