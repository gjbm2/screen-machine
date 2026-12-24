import numpy as np
from aquarium.tools import bigtank_turtle as T, bigtank_turtle_behave as B, bigtank_turtle_swim as TS
far = B._outline(); print("outline points", far.shape, "parts", {int(k): int((far[:, 3] == k).sum()) for k in np.unique(far[:, 3])})
for fold in (0, .5, .8, 1.0):
    for look in ((0, 0), (0, -.3)):
        rec = T.record(T.GLIDE_AT, (1, 1), 1.0, (fold, fold), look, 0.0, own=True)
        Q = T.stroke(far, rec["phase"], **T.posed(rec))
        k = int(Q[:, 1].argmin()); part = far[:, 3]
        print("fold %.1f look up %+.1f: lowest %.3f (part %d at %s); shell %.3f, front flippers %.3f, hind %.3f, head %.3f" % (fold, look[1], Q[k, 1], part[k], np.round(Q[k], 3),
              Q[part == 0, 1].min() if (part == 0).any() else np.nan, Q[part == 1, 1].min(), Q[part == 2, 1].min(), Q[part == 3, 1].min()))
print("the pieces' own lowest for the shell: %.3f; LIE %.3f" % ((TS._MIDDLE - TS._TALL / 2).min(), B.LIE))
