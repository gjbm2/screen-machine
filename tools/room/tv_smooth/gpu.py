import os,re,time,collections,subprocess,sys
def snap():
    c={}
    for p in filter(str.isdigit,os.listdir('/proc')):
        try: fds=os.listdir(f'/proc/{p}/fdinfo'); nm=open(f'/proc/{p}/comm').read().strip(); cl=open(f'/proc/{p}/cmdline').read()
        except OSError: continue
        for f in fds:
            try: t=open(f'/proc/{p}/fdinfo/{f}').read()
            except OSError: continue
            m=re.search(r'drm-client-id:\s*(\d+)',t)
            if not m: continue
            e={k:int(v) for k,v in re.findall(r'drm-engine-([\w-]+):\s*(\d+) ns',t)}
            who='sway' if nm=='sway' else nm+('-north' if 'north' in cl else '-south' if 'south' in cl else '')+(' gpu' if 'gpu-process' in cl else '')
            c[m[1]]=(who+' '+p,e)
    return c
T=float(sys.argv[1]); a=snap(); t=time.time(); time.sleep(T); b=snap(); d=time.time()-t; tot=collections.Counter()
for i,(w,e) in b.items():
    if i in a:
        u={k:round(100*(v-a[i][1].get(k,0))/1e9/d,1) for k,v in e.items()}
        for k,v in u.items(): tot[k]+=v
        if any(v>1 for v in u.values()): print(w,{k:v for k,v in u.items() if v>.5})
print('TOTAL % busy',dict(tot))
