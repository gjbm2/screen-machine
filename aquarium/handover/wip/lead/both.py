import json,sys,time,urllib.request as u
g=lambda x: json.load(u.urlopen(x,timeout=5)); n=int(sys.argv[1]); acc={}
for _ in range(n):
    e=g('http://127.0.0.1:8707/api/v1/status'); st=e['engine']['stats']
    for k in('fps','rt_ms','gt_ms','gpu_ms'): acc.setdefault('unreal '+k,[]).append(st.get(k,0))
    acc.setdefault('world p99_ms',[]).append(e['world'].get('p99_ms') or 0)
    for s in g('http://127.0.0.1:8702/api/diag')['sessions']:
        acc.setdefault(s['screen']+' content_fps',[]).append((s.get('window') or {}).get('content_fps') or 0)
    time.sleep(2)
for k,v in acc.items(): print('  %-24s median %6.1f  worst %6.1f'%(k,sorted(v)[len(v)//2],min(v) if 'fps' in k else max(v)))
