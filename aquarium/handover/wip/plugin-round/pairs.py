"""the paired differences (with the patches minus without) of fright.py's and fright2.py's runs"""
import re,sys,numpy as np
from pathlib import Path
P=Path(__file__).resolve().parent
for d,keys in (("pair",["highest after 25 s"]),("pair2",["highest after 25 s","mean after 25 s","at 5 s","lowest"])):
    for key in keys:
        g=lambda r,s: float(re.search(key+r" ([\d.]+)",(P/d/f"{r}_{s}.txt").read_text())[1])
        t,b=(np.array([g(r,s) for s in range(6,18)]) for r in ("tree","base")); x=t-b; se=x.std(ddof=1)/12**.5
        print(f"{d:5s} {key:18s} with {t.mean():.3f} without {b.mean():.3f}; difference {x.mean():+.3f}, spread {x.std(ddof=1):.3f}, 95% {x.mean()-2.2*se:+.3f}..{x.mean()+2.2*se:+.3f}; over 0.75: {(t>.75).sum()} and {(b>.75).sum()} of 12; pairs {np.round(x,2).tolist()}")
