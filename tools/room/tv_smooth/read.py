import json,sys,collections
N=sys.argv[1]; pc=lambda a,p:(sorted(a)[min(len(a)-1,int(p*len(a)))] if a else None)
R=[json.loads(l) for l in open(N+'.jsonl')]
net=[l.split() for l in open(N+'.jsonl.net') if l.strip()]
nn=[(float(x[1]),int(x[2])) for x in net if x[0]=='N']
def rate(w):
    k=int(w/0.05); return [(nn[i+k][0],8e-6*(nn[i+k][1]-nn[i][1])/(nn[i+k][0]-nn[i][0])) for i in range(0,len(nn)-k,max(1,k//2))]
print('LINK Mbit/s mean',round(8e-6*(nn[-1][1]-nn[0][1])/(nn[-1][0]-nn[0][0]),1),*(f'| {int(w*1000)} ms windows: p1 {pc([r for _,r in rate(w)],.01):.0f} p50 {pc([r for _,r in rate(w)],.5):.0f} p99 {pc([r for _,r in rate(w)],.99):.0f} max {max(r for _,r in rate(w)):.0f}' for w in(.1,.5,1.)))
gaps=[b[0]-a[0] for a,b in zip(nn,nn[1:]) if b[1]-a[1]<20000]; run=0;runs=[]
for a,b in zip(nn,nn[1:]):
    if b[1]-a[1]<20000: run+=b[0]-a[0]
    else:
        if run>=.1: runs.append((round(b[0]-nn[0][0],1),round(run,2)))
        run=0
print('nothing arriving for >=100 ms:',len(runs),runs[:12])
S=collections.defaultdict(list)
for x in net:
    if x[0]=='S': S[x[3]].append((float(x[1]),int(x[5]),x[2],x[6],x[7],x[9]))
for p,v in S.items():
    d=v[-1][1]-v[0][1]
    if d>3e6: print('  conn',p,'Mbit/s',round(8e-6*d/(v[-1][0]-v[0][0]),1),'per s min/max',*[round(f(8e-6*(b[1]-a[1])/(b[0]-a[0]) for a,b in zip(v,v[1:]) if b[0]>a[0]),0) for f in(min,max)],'rcv_rtt',v[-1][3],'ooo',v[-1][5])
sv=[r for r in R if r['k']=='srv']; print('SRV samples',len(sv))
if '-k' in sys.argv: print(json.dumps(sv[len(sv)//2])[:6000])
pg=collections.defaultdict(lambda:dict(f=[],b=[],e=[]))
for r in R:
    if r['k']=='page':
        for k in 'fbe': pg[r['s']][k]+=r['v'][k]
for s,v in pg.items():
    ids=collections.Counter(x[1] for x in v['f']); i=ids.most_common(1)[0][0] if ids else None
    f=[x for x in v['f'] if x[1]==i]; b=[x for x in v['b'] if x[1]==i]
    if len(f)<9: print(s,'no video frames',ids,len(v['b'])); continue
    t=(f[-1][0]-f[0][0])/1000; dt=[y[0]-x[0] for x,y in zip(f,f[1:])]; mt=[1000*(y[2]-x[2]) for x,y in zip(f,f[1:])]
    print(f'{s}: {len(f)/t:.1f} fps seen, {(f[-1][3]-f[0][3])/t:.1f} presented; gap ms p50 {pc(dt,.5):.1f} p99 {pc(dt,.99):.1f} max {max(dt):.0f}; gaps >25 ms: {sum(d>25 for d in dt)}, >50: {sum(d>50 for d in dt)}, >100: {sum(d>100 for d in dt)}; media step p50 {pc(mt,.5):.1f} p99 {pc(mt,.99):.1f}')
    print(f'   buffer s min {min(x[2] or 0 for x in b)} p5 {pc([x[2] or 0 for x in b],.05)} p50 {pc([x[2] or 0 for x in b],.5)} max {max(x[2] or 0 for x in b)}; dropped {b[-1][4]-b[0][4]} of {b[-1][3]-b[0][3]}; events',collections.Counter(x[2] for x in v['e'] if x[1]==i))
    w=collections.Counter(int((y[0]-f[0][0])/10000) for x,y in zip(f,f[1:]) if y[0]-x[0]>25); print('   gaps >25 ms by 10 s:',[w.get(k,0) for k in range(int(t//10)+1)])
