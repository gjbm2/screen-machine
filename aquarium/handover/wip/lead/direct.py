"""Watch both windows straight from the aquarium service, without the Lab's screens: measure for N s, then a photo and a 5 s clip of each."""
import asyncio,sys,json,subprocess,time,urllib.request as u; sys.path.insert(0,'/home/gjbm2/dev/screen-machine')
import aiohttp
from aquarium.service import protocol as P
D='/tmp/claude-1000/s/275215689325/scratchpad/'; tag=sys.argv[1]; secs=float(sys.argv[2])
T0=time.time(); count={}; bufs={}; live={}; stop=asyncio.Event(); grab=asyncio.Event()
async def watch(s,name):
    async with s.ws_connect(f'ws://127.0.0.1:8707/v1/view?screen={name}&w=3840&h=2160&fps=60&exhibit=reef',max_msg_size=0) as ws:
        keyed=False; asked=False
        while not stop.is_set():
            if grab.is_set() and not asked: await ws.send_str(json.dumps({"op":"idr"})); asked=True; bufs[name]=b''
            try: m=await ws.receive(timeout=1)
            except asyncio.TimeoutError: continue
            if m.type==aiohttp.WSMsgType.TEXT:
                j=json.loads(m.data); print('%5.1f'%(time.time()-T0),name,j.get('state'),j.get('why') or '',flush=True); live[name]=j.get('state')
            elif m.type==aiohttp.WSMsgType.BINARY:
                h=P.unpack_header(m.data[:P.HEADER.size])
                if h.type!=P.VIDEO: continue
                count[name]=count.get(name,0)+1
                if asked:
                    keyed=keyed or bool(h.flags&P.KEY)
                    if keyed: bufs[name]+=m.data[P.HEADER.size:]
            else: break
async def go():
    async with aiohttp.ClientSession() as s:
        ts=[asyncio.create_task(watch(s,n)) for n in('devtest-l','devtest-r')]
        while time.time()-T0<75 and [live.get(n) for n in('devtest-l','devtest-r')]!=['live','live']: await asyncio.sleep(.5)
        await asyncio.sleep(8); c0=dict(count); t0=time.time(); acc={}
        while time.time()-t0<secs:
            e=await asyncio.to_thread(lambda: json.load(u.urlopen('http://127.0.0.1:8707/api/v1/status',timeout=5))); st=e['engine']['stats'] or {}
            for k in('fps','rt_ms','gt_ms','gpu_ms'): acc.setdefault(k,[]).append(st.get(k,0))
            acc.setdefault('world p99',[]).append((e['world'] or {}).get('p99_ms') or 0); await asyncio.sleep(1.5)
        dt=time.time()-t0; print('frames a second received',{n:round((count[n]-c0[n])/dt,1) for n in c0})
        for k,v in acc.items(): print('  %-10s median %6.1f  worst %6.1f'%(k,sorted(v)[len(v)//2],min(v) if k=='fps' else max(v)))
        print(json.dumps({k:e['world'].get(k) for k in('active','in_view','events','restarts','scene','no_way')}))
        print(subprocess.run(['nvidia-smi','--query-gpu=index,memory.used,utilization.gpu','--format=csv,noheader'],capture_output=True,text=True).stdout.strip())
        grab.set(); await asyncio.sleep(5); stop.set(); await asyncio.gather(*ts,return_exceptions=True)
    for n,b in bufs.items():
        f=D+f'{tag}_{n[-1]}'; open(f+'.hevc','wb').write(b)
        r=subprocess.run(['ffmpeg','-v','error','-y','-f','hevc','-i',f+'.hevc','-vf','select=gte(n\\,8),scale=1920:-1','-frames:v','1','-q:v','3',f+'.jpg'],capture_output=True); print(n,len(b),r.stderr.decode()[-200:])
asyncio.run(asyncio.wait_for(go(),115))
