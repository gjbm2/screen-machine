"""Start one scene on both Lab screens, write what happens and keep stills, then back to art. Auto is off: else the renderer lays effects over the picture after 20 s (a mesh of triangles, 25 Dec) and takes part of the card.  python3 aquarium/handover/tools/lab_start.py OUTDIR aquarium-reef 90"""
import json,time,sys,urllib.request as u,threading
O=sys.argv[1]; SC=sys.argv[2]; T=float(sys.argv[3]); R='http://127.0.0.1:8700/api/v1'
def j(url,data=None,m='GET',t=6):
    r=u.Request(url,data=json.dumps(data).encode() if data else None,method=m,headers={'content-type':'application/json'})
    return json.load(u.urlopen(r,timeout=t))
S=('devtest-l','devtest-r'); t0=time.monotonic(); at=lambda: f"{time.monotonic()-t0:5.1f}"
def put(s,d):
    try: j(f'{R}/screens/{s}',d,'PUT',20)
    except Exception as e: print(at(),s,'PUT',e)
def both(v):
    try: j(f'{R}/room/targets',{"values":{f"screens.{s}":v for s in S},"source":"web"},'PUT',20)
    except Exception as e: print(at(),'PUT',e, getattr(e,'read',lambda:b'')()[:200])
threading.Thread(target=both,args=({"live":{"scene":SC,"auto":False}},)).start()
last={}; good=0; shots=0; nextshot=0
while time.monotonic()-t0<T:
    try:
        st=j(R+'/status')['screens']; aq=j('http://127.0.0.1:8707/api/v1/status')['engine']; ss={x['screen']:x for x in j('http://127.0.0.1:8702/api/state')['sessions']}
    except Exception as e: print(at(),'ask',type(e).__name__); time.sleep(.5); continue
    w=(j('http://127.0.0.1:8707/api/v1/status').get('world') or {}); 
    if int(time.monotonic()-t0)//10!=shots: shots=int(time.monotonic()-t0)//10; print(at(),'world',{k:w.get(k) for k in ('p50_ms','p99_ms','late','max_ms')},'fps',{k:(x.get('stats') or {}).get('content_fps') for k,x in ss.items()},flush=True)
    now={s:(st[s]['observed'].get('layer'),st[s]['observed'].get('phase'),(st[s]['observed'].get('detail') or '')[:60]) for s in S}; now['engine']=(aq['state'],)
    for s in S:
        x=ss.get(s)
        if x:
            ls=x.get('scene_state') or x.get('live_state') or {}
            pass
            if ls: now[s+' scene']=(ls.get('showing'),ls.get('engine'),ls.get('why'))
    for k,v in now.items():
        if last.get(k)!=v: print(at(),k,*v); last[k]=v
    if time.monotonic()-t0>nextshot:
        nextshot+=4
        for s in S:
            if st[s]['observed'].get('layer')=='live':
                try: open(f'{O}/{s}-{int(time.monotonic()-t0):03d}.jpg','wb').write(u.urlopen(f'{R}/screens/{s}/still.jpg',timeout=5).read())
                except Exception as e: print(at(),s,'still',e)
    time.sleep(.4)
both("art")
print(at(),'back to art')
