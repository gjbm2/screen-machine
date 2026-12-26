"""trace.py OUT SECS: both TVs' playback, the kiosk's link, the renderer and the aquarium, on one clock (kiosk clock offset measured)."""
import asyncio,json,os,sys,time,subprocess,urllib.request as u,websockets
OUT,SECS=sys.argv[1],float(sys.argv[2]); K=os.environ['KIOSK_SSH'].split()
KS=r'''
import time,subprocess,sys
T=float(sys.argv[1]); t0=time.time(); n=0; last=0
def rx():
    f=[l.split() for l in open('/proc/net/dev') if 'enp1s0' in l][0]; return int(f[1]),int(f[3]),int(f[4])
while time.time()-t0<T:
    b=rx(); print('N',round(time.time(),3),*b,flush=False)
    if n%20==0:
        c=open('/proc/stat').readline().split()[1:9]; print('C',round(time.time(),3),*c)
        o=subprocess.run(['ss','-tinH','sport','!=',':22'],capture_output=True,text=True).stdout.split('\n')
        for i in range(0,len(o)-1,2):
            if 'bytes_received' in o[i+1]:
                d=dict(x.split(':',1) for x in o[i+1].split() if ':' in x); p=o[i].split()
                print('S',round(time.time(),3),p[1],p[3],p[4],d.get('bytes_received'),d.get('rcv_rtt'),d.get('rcv_space'),d.get('rtt'),d.get('rcv_ooopack',0))
        sys.stdout.flush()
    n+=1; time.sleep(max(0,t0+n*0.05-time.time()))
'''
HOOK=r'''(()=>{ if(window.__tr) window.__tr.stop=1; const T=window.__tr={f:[],b:[],e:[],stop:0,vid:new Set()};
 const hook=v=>{ if(T.vid.has(v)) return; T.vid.add(v); const id=T.vid.size;
  ['waiting','stalled','seeking','pause','playing'].forEach(k=>v.addEventListener(k,()=>{if(!T.stop)T.e.push([Date.now(),id,k,v.currentTime])}));
  const cb=(now,m)=>{ if(T.stop) return; T.f.push([Math.round((performance.timeOrigin+m.expectedDisplayTime)*10)/10,id,+m.mediaTime.toFixed(4),m.presentedFrames]); v.requestVideoFrameCallback(cb)}; v.requestVideoFrameCallback(cb)};
 T.tick=setInterval(()=>{ if(T.stop){clearInterval(T.tick);return} document.querySelectorAll('video').forEach(v=>{ if(v.src.startsWith('blob:')||v.srcObject||(v.src===''&&v.buffered.length)) {hook(v); const n=v.buffered.length; const q=v.getVideoPlaybackQuality(); T.b.push([Date.now(),[...T.vid].indexOf(v)+1,n?+(v.buffered.end(n-1)-v.currentTime).toFixed(3):null,q.totalVideoFrames,q.droppedVideoFrames,v.playbackRate,v.paused])}})},100); return 'ok'})()'''
PULL='(()=>{const T=window.__tr; const r=JSON.stringify({f:T.f.splice(0),b:T.b.splice(0),e:T.e.splice(0),now:Date.now()}); return r})()'
def j(url): return json.load(u.urlopen(url,timeout=4))
async def page(port,name,out,end):
    tabs=j(f'http://127.0.0.1:{port}/json'); t=[x for x in tabs if '/display/' in x.get('url','') and x['type']=='page'][0]
    ws=t['webSocketDebuggerUrl']
    async with websockets.connect(ws,max_size=None,origin=None) as w:
        n=0
        async def ev(x):
            nonlocal n; n+=1; await w.send(json.dumps({'id':n,'method':'Runtime.evaluate','params':{'expression':x,'returnByValue':True}}))
            while True:
                m=json.loads(await w.recv())
                if m.get('id')==n: return m['result'].get('result',{}).get('value')
        t0=time.time(); k=await ev('Date.now()'); off=(t0+time.time())/2-k/1000
        out.write(json.dumps({'k':'off','s':name,'v':off,'url':t['url']})+'\n'); print(name,await ev(HOOK),'clock',round(off,3))
        while time.time()<end:
            await asyncio.sleep(1); out.write(json.dumps({'k':'page','s':name,'v':json.loads(await ev(PULL))})+'\n')
        await ev('window.__tr.stop=1')
async def srv(out,end):
    loop=asyncio.get_running_loop()
    while time.time()<end:
        r={'k':'srv','t':time.time()}
        for nm,url in (('aq','http://127.0.0.1:8707/api/v1/status'),('re','http://127.0.0.1:8702/api/state')):
            try: r[nm]=await loop.run_in_executor(None,j,url)
            except Exception as e: r[nm]=str(e)
        try: r['gpu']=(await loop.run_in_executor(None,lambda:subprocess.run(['/usr/lib/wsl/lib/nvidia-smi','--query-gpu=index,utilization.gpu,utilization.encoder,memory.free,clocks.gr','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=5).stdout)).split('\n')[:2]
        except Exception as e: r['gpu']=str(e)
        out.write(json.dumps(r)+'\n'); await asyncio.sleep(max(0.05,1-(time.time()-r['t'])))
async def main():
    class tun: terminate=staticmethod(lambda:0)
    import socket
    for _ in range(60):
        try: socket.create_connection(('127.0.0.1',19223),.5).close(); break
        except OSError: await asyncio.sleep(.25)
    a=time.time(); kt=float(subprocess.run(['ssh','-o','BatchMode=yes',*K,'date +%s.%N'],capture_output=True,text=True).stdout)
    end=time.time()+SECS; out=open(OUT,'w'); out.write(json.dumps({'k':'koff','v':(a+time.time())/2-kt})+'\n')
    ks=subprocess.Popen(['ssh','-o','BatchMode=yes',*K,f'python3 - {SECS}'],stdin=subprocess.PIPE,stdout=open(OUT+'.net','w')); ks.stdin.write(KS.encode()); ks.stdin.close()
    try: r=await asyncio.gather(page(19222,'north',out,end),page(19223,'south',out,end),srv(out,end),return_exceptions=True); print([x for x in r if x])
    finally: tun.terminate(); ks.wait(20); out.close()
asyncio.run(main())
