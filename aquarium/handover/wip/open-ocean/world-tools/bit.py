import glob,os,pickle,time,numpy as np
from aquarium.service.world import open_ocean_school as M
f=sorted(glob.glob(os.path.dirname(os.path.abspath(__file__))+"/scan_*.pkl"),key=os.path.getmtime)[-2]
s,k=pickle.load(open(f,"rb"))[:2]; s.calm_in=s.calm_in.astype(np.int8)
H=k.hunters()
for _ in range(40): s.step(1/60,H)
print("n",s.n,"cell",s.cell,"near",np.median(s.near),"share calm %.2f wary %.2f"%((s.calm_in==2).mean(),(s.calm_in==0).mean()))
@M.fast
def seven(q,start,order,lo,cell,dim,L,hits,every,off):
    who,far=np.empty(7,np.int64),np.empty(7); cols=((0,0),(0,1),(0,-1),(1,0),(-1,0),(1,1),(1,-1),(-1,1),(-1,-1)); n=0
    for k in range(len(q)):
        if (order[k]+off)%every: continue
        n+=M._seven(q,start,lo,cell,dim,cols,k,q[k,0],q[k,1],q[k,2],q[k,3],q[k,4],q[k,5],who,far)
    return n
@M.fast
def cand(q,start,lo,cell,dim):
    n=0
    for k in range(0,len(q),50):
        a,b,c=int((q[k,0]-lo[0])/cell),int((q[k,1]-lo[1])/cell),int((q[k,2]-lo[2])/cell)
        for e in range(a-1,a+2):
            for f in range(b-1,b+2):
                box=(e*dim[1]+f)*dim[2]; n+=start[box+c+2]-start[box+c-1]
    return n/(len(q)/50)
print("candidates",cand(s.q,s.start,s.lo,s.cell,s.dim))
def best(f,n=150):
    t=[]
    for i in range(n):
        a=time.perf_counter_ns(); f(i); t.append(time.perf_counter_ns()-a)
    return np.percentile(t,5)/1e6
seven(s.q,s.start,s.order,s.lo,s.cell,s.dim,s.L,None,8,0)
print("search for 1/8 of all: %.2f ms"%best(lambda i:seven(s.q,s.start,s.order,s.lo,s.cell,s.dim,s.L,None,8,i%8)))
for c in (.8,.65,.5):
    cell=s.cell*c; dim=(s.span/cell).astype(np.int64)+1
    if dim.prod()>M.BOXES: print("too many"); break
    M._sort(s.p,s.h,s.rate,s.veer,s.lo,cell,dim,s.start,s.order,s.key,s.q)
    print(c,"cand",cand(s.q,s.start,s.lo,cell,dim),"search %.2f"%best(lambda i:seven(s.q,s.start,s.order,s.lo,cell,dim,s.L,None,8,i%8)),"found",seven(s.q,s.start,s.order,s.lo,cell,dim,s.L,None,8,0)/(s.n/8))
r=s.row
def think(calm,H):
    row=(r["apart"]*1.5,r["near"]*1.5,r["align"],r["wander"],r["gather"],r["follow"],r["flee"],s.high,s.low,*map(float,r["water"]),r["turn_with"],r["skin"])
    M._sort(s.p,s.h,s.rate,s.veer,s.lo,s.cell,s.dim,s.start,s.order,s.key,s.q)
    keep=s.calm_in.copy()
    def f(i):
        s.calm_in[:]=keep if calm is None else calm
        a=time.perf_counter_ns()
        M._think(0,s.n,i%8,8,8/60,s.q,s.start,s.order,s.lo,s.cell,s.dim,s.crowd,s.lo,H,row,s.L,s.own,s.bold,s.luck,s.will,s.fear,s.rest,s.near,s.want.copy(),s.pace.copy(),s.shy.copy(),s.h,s.mate,s.lean,s.calm_in,s.slot,s.p,s.rate,s.veer,s.seven,s.many,(i//8)%6)
        T.append(time.perf_counter_ns()-a)
    T=[]
    for i in range(240): f(i)
    s.calm_in[:]=keep
    return np.percentile(T,5)/1e6,np.mean(np.sort(T)[:120])/1e6
think(None,H)
print("think as it is",think(None,H)); print("no hunters",think(None,H[:0])); print("all wary",think(0,H)); print("all uneasy",think(1,H)); print("all calm",think(2,H))
