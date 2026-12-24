import pickle, sys, numpy as np, os
S = sys.argv[1]; d = pickle.load(open(S + "/rec1.pkl", "rb")); F, fps, pane = d["frames"], d["fps"], d["pane"]; eye, mid, w = pane["eye"], pane["mid"], pane["width"]
def seen(P):
    k = eye[2] / (eye[2] - P[:, 2]); x, y = eye[0] + (P[:, 0] - eye[0]) * k, eye[1] + (P[:, 1] - eye[1]) * k
    return bool(((np.abs(x - mid[0]) < w * .52) & (np.abs(y - mid[1]) < w * .3)).any())
for k in range(4):
    out = [{**fr, "animals": [a for a in fr["animals"] if seen(a[2])]} for fr in F[int(k * 5 * fps):int((k + 1) * 5 * fps)]]
    pickle.dump({**d, "frames": out}, open(f"{S}/seg{k}.pkl", "wb"), protocol=4); print(k, os.path.getsize(f"{S}/seg{k}.pkl") >> 20, "MB", flush=True)
out = [{**fr, "animals": [(a[0], a[1], a[2][::2], a[3], a[4]) for a in fr["animals"]]} for fr in F[2 * fps:12 * fps]]
pickle.dump({**d, "frames": out}, open(f"{S}/segtop.pkl", "wb"), protocol=4); print("top", os.path.getsize(f"{S}/segtop.pkl") >> 20, "MB")
os.remove(S + "/rec1.pkl")
