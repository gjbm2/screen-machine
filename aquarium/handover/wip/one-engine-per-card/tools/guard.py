"""Beside lab_start.py: both cards and the engines once a second, to disk at once. Ends the run at the first sign of a stall."""
import json,os,subprocess,sys,time,urllib.request as u
out=open(sys.argv[1],'a'); T=float(sys.argv[2]); t0=time.time()
def say(*a):
    print(time.strftime('%H:%M:%S'),*a,file=out,flush=True); os.fsync(out.fileno())
def j(url):
    return json.load(u.urlopen(url,timeout=5))
def art(why):
    say('ABORT',why)
    r=u.Request('http://127.0.0.1:8700/api/v1/room/targets',data=json.dumps({"values":{f"screens.{s}":"art" for s in('devtest-l','devtest-r')},"source":"web"}).encode(),method='PUT',headers={'content-type':'application/json'})
    try: u.urlopen(r,timeout=10)
    except Exception as e: say('art',e)
    sys.exit(3)
live={}
while time.time()-t0<T:
    a=time.time()
    try: g=subprocess.run(['/usr/lib/wsl/lib/nvidia-smi','--query-gpu=index,utilization.gpu,utilization.encoder,memory.used,memory.free,temperature.gpu,clocks.gr','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=6).stdout.strip().split('\n')
    except subprocess.TimeoutExpired: art('the driver did not answer in 6 s')
    took=time.time()-a
    try:
        d=j('http://127.0.0.1:8707/api/v1/status'); w=d.get('world') or {}
        e=[(x['adapter'],x['state'],x['screens'],x['crowded'],{k:(x.get('stats') or {}).get(k) for k in('fps','gpu_ms','rt_ms','encode_ms','late','vram_mb')},x['failures']) for x in d['engines']]
        ss={x['screen']:(x.get('stats') or {}).get('content_fps') for x in j('http://127.0.0.1:8702/api/state')['sessions']}
    except Exception as x: e,w,ss=type(x).__name__,{},{}
    say(round(took,2),[l.replace(' ','') for l in g],e,'step',w.get('p50_ms'),w.get('p99_ms'),'tv',ss)
    for l in g:
        f=l.split(', ')
        if f[0]=='1' and int(f[4])<700: art(f'only {f[4]} MB free on the P4000')
    if isinstance(e,list) and any(x[5]>=1 for x in e): art('an engine failed')
    time.sleep(max(0,1-took))
