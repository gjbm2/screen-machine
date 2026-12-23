"""levels.py <comp.py's out folder>: colour levels of the steel, seal, glass and corners, and sill against head in linear light."""
import sys, numpy as np; from PIL import Image
import os; d=sys.argv[1]
lin=lambda v: np.where(v<=10.3, v/255/12.92, ((v/255+0.055)/1.055)**2.4); lum=lambda c:(lin(c)*[.2126,.7152,.0722]).sum(-1)
f=lambda c:"/".join(str(int(round(v))) for v in c)
for n in ("noon","reef","side","dusk","first"):
    if not os.path.exists(f"{d}/{n}.png"): continue
    o=np.asarray(Image.open(f"{d}/{n}.png")).astype(float)
    m=slice(1700,2140); head=o[4:10,m].mean((0,1)); sill=o[-10:-4,m].mean((0,1))
    print(f"== {n}: head {f(head)} sill {f(sill)} linear ratio {lum(sill)/lum(head):.2f}")
    print("  head whole span %.4f sill whole span %.4f (linear)"%(lum(o[4:10,300:3540]).mean(),lum(o[-10:-4,300:3540]).mean()))
    for nm,x in (("left",slice(5,17)),("right",slice(-17,-5))): print("  ",nm,"y 200..1960:",[f(o[y-20:y+20,x].mean((0,1))) for y in (200,500,800,1100,1400,1700,1960)])
    print("   top y0..26:",[f(o[y,1800:1900].mean(0)) for y in range(0,28,2)]); print("   bottom:",[f(o[2159-y,1800:1900].mean(0)) for y in range(0,28,2)])
    print("   left x0..38:",[f(o[1060:1100,x].mean(0)) for x in range(0,40,2)])
    for nm,fy,fx in (("tl",0,0),("tr",0,1),("bl",1,0),("br",1,1)):
        p=lambda k: np.mean([o[(k+i) if not fy else 2159-k-i,(k-i) if not fx else 3839-k+i] for i in range(-3,4) if k-abs(i)>=0],0)
        print("  ",nm,[f"{k}:{f(p(k))}" for k in (1,8,15,22,28,32,36,40,44,50,56,62,66,70,80)])
