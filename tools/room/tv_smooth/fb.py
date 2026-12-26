import json,sys,collections
pc=lambda a,p:round(sorted(a)[min(len(a)-1,int(p*len(a)))],1)
for s in('north','south'):
    ev=json.load(open(f'/tmp/tv_smooth/tr-{s}.json'))
    fb=sorted((e['ts']/1000,e['args'].get('discarded')) for e in ev if e['name']=='WaylandFrameManager::HandleFeedback'); T=(fb[-1][0]-fb[0][0])/1000
    t=[a for a,d in fb if not d]; d=[b-a for a,b in zip(t,t[1:])]
    print(f'{s}: {len(fb)/T:.1f} commits/s, {len(t)/T:.1f} shown/s, discarded {len(fb)-len(t)}; late (>25 ms) {sum(x>25 for x in d)} in {T:.0f}s = {60*sum(x>25 for x in d)/T:.0f}/min, >42 ms {sum(x>42 for x in d)}, max {max(d):.0f} ms; swap throttled/s {sum(e["name"]=="Swap throttled" for e in ev)/T:.0f}')
    g=collections.Counter(int((b-t[0])/1000) for a,b in zip(t,t[1:]) if b-a>25); print('   late by second:',[g.get(i,0) for i in range(int(T)+1)])
