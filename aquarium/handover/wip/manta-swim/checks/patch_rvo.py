"""patch_rvo.py folder : reciprocal avoidance between swimming mantas (each takes half: RVO, van den Berg 2008), a fixed tie-break (pass to the
right), and the swimming manta started on the live ring. Applied in place to <folder>'s bigtank_ahead.py, bigtank_manta_swim.py, bigtank.py."""
import sys
F = sys.argv[1]
def sub(name, pairs):
    p = f"{F}/{name}"; s = open(p).read()
    for a, b in pairs:
        assert s.count(a) == 1, (name, a[:70], s.count(a))
        s = s.replace(a, b)
    open(p, "w").write(s)

# --- the look ahead
sub("bigtank_ahead.py", [
("""def _weigh(pos, yaw, pitch, w, speed, lag, size, hardest, steepest, turn, climb, last_t, last_c, tracks, sizes, share, room, sand, air, rocks, steady=1.0, deeper=0.0):""",
 """def _weigh(pos, yaw, pitch, w, speed, lag, size, hardest, steepest, turn, climb, last_t, last_c, tracks, sizes, share, room, sand, air, rocks, steady, deeper, mutual, pass_right):"""),
("""    n, mine = len(tracks), np.empty((TRACK, 4))
    best, take_t, take_c, nearest, plain = 1e18, turn, climb, 99.0, 99.0
""",
 """    n, mine, base = len(tracks), np.empty((TRACK, 4)), np.empty((TRACK, 4))
    best, take_t, take_c, nearest, plain = 1e18, turn, climb, 99.0, 99.0
    # (`mutual`: one that weighs it back the same way. It takes half of what parts them and counts on the other for the rest, as the other does
    # (reciprocal velocity obstacles, van den Berg 2008): its way round from its wish is taken to be met by the other's, the same and opposite.
    # Weighing the other as going on as it is, two slow turners each dodged the other's last plan, and both went the same way, or neither)
    shared = False
    for j in range(n):
        shared = shared or mutual[j] > 0
"""),
("""            _track(pos, yaw, pitch, w, speed, t, c, lag, keeps, mine)
            near = 99.0
            for j in range(n):
                worst = 0.0
                for k in range(TRACK):
                    dx, dy, dz = mine[k, 0] - tracks[j, k, 0], mine[k, 1] - tracks[j, k, 1], mine[k, 2] - tracks[j, k, 2]
""",
 """            _track(pos, yaw, pitch, w, speed, t, c, lag, keeps, mine)
            if shared:
                _track(pos, yaw, pitch, w, speed, turn, climb, lag, keeps, base)
            near, meet = 99.0, 0.0
            for j in range(n):
                worst = 0.0
                for k in range(TRACK):
                    ox, oy, oz = tracks[j, k, 0], tracks[j, k, 1], tracks[j, k, 2]
                    if mutual[j] > 0:
                        ox, oy, oz = ox - (mine[k, 0] - base[k, 0]), oy - (mine[k, 1] - base[k, 1]), oz - (mine[k, 2] - base[k, 2])
                    dx, dy, dz = mine[k, 0] - ox, mine[k, 1] - oy, mine[k, 2] - oz
"""),
("""                total += YIELD * share[j] * worst
            wall = 0.0
""",
 """                total += YIELD * share[j] * worst
                if mutual[j] > 0:
                    meet = max(meet, worst)
            # (and which way, when either would do, by a rule both keep: each passes to its right. Left to the sums, each took the side the other
            # had just left, and they flipped)
            total += pass_right * meet * max(turn - t, 0.0) / hardest
            wall = 0.0
"""),
("""            share.append(mine_to)
        r, (x, _, z) = self.rocks, a.pos""",
 """            share.append(mine_to)
            mutual.append(1.0 if getattr(a, "reciprocal", False) and getattr(o, "reciprocal", False) else 0.0)
        r, (x, _, z) = self.rocks, a.pos"""),
("""        reach, tracks, sizes, share = float(a.speed) * SEEN + mine.max(), [], [], []""",
 """        reach, tracks, sizes, share, mutual = float(a.speed) * SEEN + mine.max(), [], [], [], []"""),
("""float(getattr(a, "steady", 1.0)), float(getattr(a, "deep", 0.0)))""",
 """float(getattr(a, "steady", 1.0)), float(getattr(a, "deep", 0.0)),
                                   np.array(mutual, float), float(getattr(a, "pass_right", 0.0)))"""),
])

# --- the swimming manta: the wall rule's side, its flags
sub("bigtank_manta_swim.py", [
("""def _best_out(pos, yaw, pitch, w, speed, lag, size, over, hard, steepest, short0, short1, side, was, climbed, tracks, sizes, sand, air, rocks, shares):
    best, take, best_climb = 1e18, side, 0.0
    mine = np.empty((A_.TRACK, 4))
""",
 """def _best_out(pos, yaw, pitch, w, speed, lag, size, over, hard, steepest, short0, short1, side, was, climbed, tracks, sizes, sand, air, rocks, shares, mutual, pass_right):
    best, take, best_climb = 1e18, side, 0.0
    mine, base = np.empty((A_.TRACK, 4)), np.empty((A_.TRACK, 4))
    A_._track(pos, yaw, pitch, w, speed, w, pitch, lag, 8.0, base)              # as it is going: the other meets its way round from that (A_._weigh)
"""),
("""            for j in range(len(tracks)):
                worst = 0.0
                for k in range(A_.TRACK):
                    dx, dy, dz = mine[k, 0] - tracks[j, k, 0], mine[k, 1] - tracks[j, k, 1], mine[k, 2] - tracks[j, k, 2]
""",
 """            meet = 0.0
            for j in range(len(tracks)):
                worst = 0.0
                for k in range(A_.TRACK):
                    ox, oy, oz = tracks[j, k, 0], tracks[j, k, 1], tracks[j, k, 2]
                    if mutual[j] > 0:
                        ox, oy, oz = ox - (mine[k, 0] - base[k, 0]), oy - (mine[k, 1] - base[k, 1]), oz - (mine[k, 2] - base[k, 2])
                    dx, dy, dz = mine[k, 0] - ox, mine[k, 1] - oy, mine[k, 2] - oz
"""),
("""                total += A_.YIELD * shares[j] * worst
""",
 """                total += A_.YIELD * shares[j] * worst
                if mutual[j] > 0:
                    meet = max(meet, worst)
            total += pass_right * meet * (1.0 if s < 0 else 0.0)                 # (to its right, as in the look ahead)
"""),
("""            share.append(1.0 if (o.rank, id(o)) > (a.rank, id(a)) or (-float(way @ a.A[:, 2]) > .5 and -float(way @ o.A[:, 2]) > .2) else A_.LESS)
""",
 """            share.append(1.0 if (o.rank, id(o)) > (a.rank, id(a)) or (-float(way @ a.A[:, 2]) > .5 and -float(way @ o.A[:, 2]) > .2) else A_.LESS)
            mutual.append(1.0 if getattr(o, "reciprocal", False) else 0.0)
"""),
("""        a, tracks, sizes, share = self, [], [], []
""",
 """        a, tracks, sizes, share, mutual = self, [], [], [], []
"""),
("""                         self.ahead.sand, self.ahead.air, r, np.array(share, float))""",
 """                         self.ahead.sand, self.ahead.air, r, np.array(share, float), np.array(mutual, float), PASS)"""),
("""    deep = DEEP
""",
 """    deep = DEEP
    reciprocal, pass_right = True, property(lambda self: PASS)       # with another of its own: each takes half, and passes to its right (bigtank_ahead._weigh)
"""),
("""DEEP = 2.0 """,
 """PASS = .3                                       # what turning left of its wish costs, for each unit of a meeting with one that weighs it back: the tie-break
DEEP = 2.0 """),
])

# --- the world: it begins where the live ones do
sub("bigtank.py", [
("""        from aquarium.tools import bigtank_manta_swim as MS
        pos, yaw = _on_ring(MS.LAPS, 1.0, angle, s["sense"][k], s["level"][k])
""",
 """        from aquarium.tools import bigtank_manta_swim as MS          # (on the live ring, heading along it, as the live ones begin)
"""),
])
print("patched", F)
