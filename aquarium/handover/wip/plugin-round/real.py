import numpy as np,glob
for s in ("1612480","1890000"):
    W=[]
    for f in sorted(glob.glob(f"/tmp/claude-1000/s/275215689325/scratchpad/plugin2/noaa/{s}-*.csv")):
        rows=[l.split(",") for l in open(f).read().splitlines()[1:]]
        w=np.array([float(r[1]) if len(r)>1 and r[1].strip() else np.nan for r in rows]); 
        if len(w)<1000: continue
        W.append(w)
        h=np.array([int(r[0][11:13]) for r in rows]); 
        d=lambda n: np.abs(w[n:]-w[:-n])
        q=lambda n:(np.nanmedian(d(n)),np.nanpercentile(d(n),95))
        by=[np.nanmean(w[h==k]) for k in range(24)]
        # hourly means: slow part only
        m=w[:len(w)//10*10].reshape(-1,10); m=np.nanmean(m,1); e=np.abs(m[1:]-m[:-1])
        print(s,f[-12:-4],"mean %.1f sd %.1f 5-95%% %.1f..%.1f"%(np.nanmean(w),np.nanstd(w),*np.nanpercentile(w,[5,95])),"|d| med/95: 6min %.1f/%.1f 30min %.1f/%.1f 1h %.1f/%.1f 3h %.1f/%.1f 12h %.1f/%.1f"%(q(1)+q(5)+q(10)+q(30)+q(120)),"hour means apart %.1f/%.1f"%(np.nanmedian(e),np.nanpercentile(e,95)),"by hour %.1f..%.1f"%(min(by),max(by)))
