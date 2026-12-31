"""Finds the motor's gains on what the tank asks of it: each setting flies 24 mantas through random wishes, then a hard turn from wherever that left
them (outs.py). Scored on the water the hard turn takes, the turns that never come round, how well it follows its wishes, sliding, height, slowness.
Usage: tune.py [generations] [settings a generation] [seed] [start.json] ; prints the best, and writes it to tune_best_<seed>.json beside the start"""
import sys, json, numpy as np
from bench import fly
from aquarium.tools.bigtank_manta_swim import _GAINS
GEN, POP, seed = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]); rng = np.random.default_rng(seed)
VARY = {"turn_bank": (.6, 1.4), "roll_rate": (.4, 1.6), "k_roll": (.8, 4), "k_p": (0, 1.5), "k_ri": (0, .6), "twist_most": (.35, .9), "twist_hold": (.2, .7), "k_tn": (0, 1.5), "k_pitch": (.8, 4), "k_trim": (.2, 1.6), "k_climb": (.5, 2.2),
        "pull_least": (.25, .8), "pull_most": (.35, .7), "both": (.5, 1.5), "round": (0, 3), "k_yaw": (.1, 2), "yaw_gain": (.5, 2), "k_slip": (0, 4), "slip_bank": (0, 1.5), "ease_off": (0, 1), "slow": (0, 1), "no_push": (0, 1), "k_drag": (0, 1.2),
        "k_lean": (0, .6), "nose_yaw": (0, 2), "lean_most": (.25, .5), "lean_rate": (.4, 1.4)}
names = list(VARY); m = 24; T, dt = 60, 1 / 60; K = T * 60
def wishes(gen):
    r = np.random.default_rng([7, gen % 3]); turn, climb = np.zeros((K, m)), np.zeros((K, m)); at = (2280 + r.uniform(0, 360, m)).astype(int); side = np.where(np.arange(m) % 2, 1, -1)
    for j in range(m):
        for a, lo, hi, sd, most in ((turn, 4, 11, .13, .28), (climb, 4, 12, .13, .3)):
            i = 480
            while i < K: q = int(r.uniform(lo, hi) * 60); a[i : i + q, j] = np.clip(r.normal() * sd, -most, most); i += q
        turn[at[j]:, j] = side[j] * .28
    return turn, climb, at, side
def run(sets, gen):
    turn, climb, at, side = wishes(gen); n = len(sets)
    def program(t, mo): i = min(int(t * 60 + .5), K - 1); mo.turn[:] = np.tile(turn[i], n); mo.climb[:] = np.tile(climb[i], n)
    L = fly(n * m, T, program, {k: np.repeat([s[k] for s in sets], m) for k in names}); out = []
    late = np.stack([np.interp(np.arange(K) - 120, np.arange(K), turn[:, j]) for j in range(m)], 1)
    for i, s in enumerate(sets):
        far, sec, dy, sl, er, slow, busy = [], [], [], [], [], [], []
        for j in range(m):
            J, i0 = i * m + j, at[j]; w = slice(i0, i0 + 900); h = L["head"][i0, J]; v = (L["x"][w, J] - L["x"][i0, J]) * np.sin(h) - (L["z"][w, J] - L["z"][i0, J]) * np.cos(h); far.append(v.max())
            r = side[j] * (L["head"][w, J] - h) > np.pi / 2; sec.append(r.argmax() * dt if r.any() else 99); dy.append(abs(L["y"][w, J] - L["y"][i0, J]).max()); q = slice(600, i0)
            rate = (L["head"][q, J][120:] - L["head"][q, J][:-120]) / 2; er.append(np.abs(rate - late[q, j][60:-60][: len(rate)]).mean()); sl.append(np.percentile(np.abs(L["slip"][600:, J]), 95)); slow.append((L["u"][600:, J] < .4).mean())
            busy.append(np.abs(np.diff(L["twist"][600:, J])).sum() / (T - 10) + np.abs(np.diff(L["lean"][600:, J])).sum() / (T - 10))
        g = dict(far=np.median(far), far90=np.percentile(far, 90), never=sec.count(99), dy=np.mean(dy), err=np.degrees(np.mean(er)), slip=np.mean(sl), slow=100 * np.mean(slow), busy=np.mean(busy))
        c = g["far"] + .6 * g["far90"] + .7 * g["never"] + .7 * g["dy"] + .5 * g["err"] + 8 * g["slip"] + .1 * g["slow"] + 1.0 * g["busy"]; out.append((c if np.isfinite(c) else 1e9, {k: round(float(v), 2) for k, v in g.items()}, s))
    return out
base = {g: _GAINS[g] for g in names}
if len(sys.argv) > 4: base.update({k: v for k, v in json.load(open(sys.argv[4])).items() if k in VARY})
near = lambda s, w: {g: float(np.clip(s[g] + rng.normal() * w * (VARY[g][1] - VARY[g][0]) * (rng.random() < .5), *VARY[g])) for g in names}
pool = [base] + [near(base, .3) for _ in range(POP - 1)]
for gen in range(GEN):
    done = sorted(run(pool, gen), key=lambda r: r[0]); best = done[: max(POP // 4, 3)]                  # (the wishes change, so the best fly again)
    if gen % 3 == 0 or gen == GEN - 1:
        print("%2d: best %.2f middle %.2f %s" % (gen, done[0][0], done[len(done) // 2][0], json.dumps(best[0][1])), flush=True)
    keep = [b[2] for b in best]; mean = {g: float(np.mean([k[g] for k in keep])) for g in names}
    json.dump(mean, open(sys.argv[5] if len(sys.argv) > 5 else "tune_best_%d.json" % seed, "w")); w = .2 * .93 ** gen
    pool = [mean] + keep[:3] + [near({g: keep[rng.integers(len(keep))][g] if rng.random() < .6 else mean[g] for g in names}, w) for _ in range(POP - 4)]
print("mean of the best:", json.dumps({k: round(v, 3) for k, v in mean.items()}))
