"""The engine itself with the boat: a private engine (project AquariumBoat, P4000, own link port) fed with a recorded visit, its video kept and stills taken.
Fashioned after wip/fast-start/start_bench.py. From the run tree (mkrun.py), the shared session's lock held:
    ./engine.sh RUN REC.pkl NAME [win=devtest-r | devtest-l+devtest-r] [from=0] [secs=20] [shots=2,8,12] [w=1920 h=1080 res=0.6] [bench=1] [wake=1] [hold=TICK] [sea=SEC]
hold: one tick over and over (a still world; the sea goes on). sea: the sea too stands still, at this second (sm.Sea.Time), so that two plug-ins or two sets of materials can be laid over each other. bench: sm.Wake 0 and 1 in turns, five times each, 6 s a turn, GPU time a frame.
It starts nothing while a screen is live or an aquarium is watched, and ends its engine at once if that begins."""
import asyncio,json,os,pickle,re,socket,statistics,subprocess,sys,time,uuid
from pathlib import Path
from aquarium.service import config, protocol as P
from aquarium.service.supervisor import _environment
from aquarium.tools.common import win, workspace
def quiet():
    """What engine.sh last heard. It asks, not this program: smconfig keeps the repo's tools off every live port."""
    f=Path(os.environ['BENCH_WATCH'])
    try: said,old=f.read_text().strip(),time.time()-f.stat().st_mtime
    except OSError: return False,'no answer about who is watching'
    return (False,'an answer %.0f s old'%old) if old>12 else (said=='quiet',said)
import yaml
from aquarium.service.daylight import Day
A=dict(x.split('=',1) for x in sys.argv[3:]); COPY=workspace()/'unreal'/A['project']; assert A['project'] in ('AquariumBoatPub','AquariumLook'); OUT=workspace()/'renders'/'private'/'look'; OUT.mkdir(parents=True,exist_ok=True); PORT=18718
g=lambda k,d:type(d)(A.get(k,d))
def ps(c): return subprocess.run(['powershell.exe','-NoProfile','-Command',c],capture_output=True,text=True,cwd='/mnt/c').stdout.strip()
def card(): return int(subprocess.run(['nvidia-smi','-i','1','--query-gpu=memory.used','--format=csv,noheader,nounits'],capture_output=True,text=True).stdout)
def restamp(msg,seq,t):
    out,at=b'',0
    while at<len(msg):
        h=P.unpack_header(msg[at:at+32]); out+=P.pack_header(h.type,h.size,flags=h.flags,seq=seq,time=t,index=h.index,epoch=1)+msg[at+32:at+32+h.size]; at+=32+h.size
    return out
class Run:
    def __init__(s,rec,name):
        s.d=pickle.load(open(rec,'rb')); s.mom=s.d.get('moments'); s.at=next(iter(s.mom)) if s.mom else None; s.d.setdefault('msgs',s.mom[s.at] if s.mom else None); s.name=name; s.run=uuid.uuid4().hex[:12]; s.next=0; s.waiting={}; s.says=[]; s.first=asyncio.Event(); s.ready=asyncio.Event(); s.frames=[]; s.control=None; s.most=0
        s.wins=g('win','devtest-r').split('+'); s.video=[open(OUT/(name+x+'.h265'),'wb') for x in (['']+['.'+v for v in s.wins[1:]])]; s.other=[[] for _ in s.wins]; s.before=[0]*len(s.wins); s.t0=None; s.tick=0; s.came=[]
    async def ask(s,op,timeout=120,**f):
        s.next+=1; fu=s.waiting[s.next]=asyncio.get_running_loop().create_future(); s.control.write(json.dumps({'id':s.next,'op':op,**f}).encode()+b'\n')
        r=await asyncio.wait_for(fu,timeout)
        if not r.get('ok'): s.says.append('%s %s: %s'%(op,f.get('name',''),r.get('error')))
        return r
    async def serve(s,r,w):
        try:
            hello=json.loads(await r.readline())
            if hello.get('run')!=s.run: return
            if hello['role']=='control':
                s.control=w; t=asyncio.create_task(s.setup())
                while line:=await r.readline():
                    m=json.loads(line)
                    if m.get('id') in s.waiting: s.waiting.pop(m['id']).set_result(m)
                    else: s.says.append(line.decode().strip()[:200])
            elif hello['role']=='state':
                await s.ready.wait(); w.write(s.d['roster']); t=time.monotonic(); k=n=0; m=s.d['msgs']; a=int(g('from',0.0)*60); hold=g('hold',-1)
                while True:
                    if s.t0 is None and s.first.is_set() and s.steady(): s.t0=time.monotonic(); s.k0=s.k=k      # it stands still until the picture has settled
                    s.k=k; s.tick=hold if hold>=0 else min(a+(k-s.k0 if s.t0 else 0),len(m)-1)
                    m=s.mom[s.at] if s.mom else m; w.write(restamp(m[min(s.tick,len(m)-1)],k,100+k/60)); await w.drain(); k+=1 if not s.t0 or time.monotonic()-s.came[-1]<0.3 else 0; await asyncio.sleep(max(0,t+n/60-time.monotonic())); n+=1
            else:
                while True:
                    h=P.unpack_header(await r.readexactly(32)); b=await r.readexactly(h.size)
                    n=time.monotonic()
                    s.video[h.index].write(b)
                    if h.index:
                        if s.t0: s.other[h.index].append(n-s.t0)
                        else: s.before[h.index]+=1
                        continue
                    if not s.first.is_set(): s.seen=s.gap=n; s.first.set()
                    if s.came and n-s.came[-1]>0.3: s.gap=n
                    s.came.append(n)
                    if s.t0: s.frames.append(time.monotonic()-s.t0)
        except (OSError,asyncio.IncompleteReadError): pass
        finally: w.close()
    async def setup(s):
        q={**config.quality()['laptop'],**s.d.get('render',{}),'sm.OneFamily':1,'r.AllowOcclusionQueries':0,'sm.Wake':g('wake',1),**({'sm.Sea.Time':g('sea',0.0)} if 'sea' in A else {})}
        for n,v in q.items(): await s.ask('cvar',name=n,value=str(v))
        await s.ask('species',list=s.d['species']); s.ready.set()
        for i,x in enumerate(s.wins): await s.ask('view_open',view=i,screen='boat%d'%i,w=g('w',1920),h=g('h',1080),fps=g('fps',60),resolution=g('res',0.6),bitrate=60_000_000,**s.d['windows'][x])
    async def until(s,x):
        """x seconds of the world since it began to play (it stands still while the graphics driver does)."""
        end=time.monotonic()+x*3+120
        while s.k-s.k0<x*60:
            if time.monotonic()>end or s.proc.poll() is not None: raise RuntimeError('the engine is gone or stands still')
            await asyncio.sleep(0.02)
    def steady(s):
        """Pictures have come without a gap for 8 s: the first ones are followed by half a minute of compiling."""
        n=time.monotonic(); return n-s.seen>8 and len(s.came)>60 and s.came[-1]>n-0.3 and n-s.gap>8
    def end(s): ps(f"Get-CimInstance Win32_Process -Filter \"Name='UnrealEditor-Cmd.exe'\" | Where-Object {{ $_.CommandLine -like '*-SMRun={s.run}*' }} | ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force }}")
    async def guard(s,proc):
        while proc.poll() is None:
            await asyncio.sleep(2); ok,why=await asyncio.to_thread(quiet); s.most=max(s.most,await asyncio.to_thread(card))
            if not ok or s.most>7800: s.says.append('ended: %s, card %d'%(why,s.most)); await asyncio.to_thread(s.end); return
    async def shot(s,name):
        for i,x in enumerate(s.wins):
            p=OUT/(s.name+'_'+name+'_'+x[-1]+'.png'); p.unlink(missing_ok=True); r=await s.ask('shot',view=i,path=win(OUT)+'\\'+p.name); print('shot',p.name,r.get('ok'),'tick',s.tick,flush=True)
    async def stills(s):
        day=Day(yaml.safe_load(open(A['day']))) if 'day' in A else None
        if day:
            built={}
            for p in day.built: built[p]=(await s.ask('get',path=p))['value']
            day.engine(built); print('built',built,flush=True); res=built
        for t in [float(q) for q in A.get('hours',A.get('moments','')).split(',')]:
            s.at=min(s.mom,key=lambda q:abs(q-t))
            if day:
                for p,v in day.light(t).items(): await s.ask('set',path=p,value=v,ramp_s=0.0)
            await asyncio.sleep(g('rest',9.0))
            for i,x in enumerate(s.wins):
                p=OUT/('%s_%05.2f_%s.png'%(s.name,t,x[-1])); p.unlink(missing_ok=True); r=await s.ask('shot',view=i,path=win(OUT)+'\\'+p.name); print('shot',p.name,r.get('ok'),flush=True)
            await asyncio.sleep(1.5)
    async def main(s):
        host=os.environ['BENCH_HOST']; server=await asyncio.start_server(s.serve,host,PORT,limit=4<<20)
        exe,_=config._paths()
        argv=[str(exe),win(COPY/'Aquarium.uproject'),s.d['map'],'-game','-RenderOffscreen','-unattended','-nosplash','-nosound','-NoVerifyGC','-NoLiveCoding','-NoP4','-AssetGatherAll=false',
              f'-SMLink={host}:{PORT}',f'-SMRun={s.run}','-ExecCmds=DisableAllScreenMessages','-graphicsadapter=1','-csvGpuStats','-dpcvars=sm.OneFamily=1,r.AllowOcclusionQueries=0,r.RDG.Validation=0',f'-AbsLog={win(OUT)}\\{s.name}.log']
        assert A['project'] in argv[1]; ok,why=quiet(); used=card(); print('card before',used,'MiB',flush=True)
        if not ok: sys.exit('not now: '+why)
        if used>5200: sys.exit('no room beside the resident session')
        s.proc=proc=subprocess.Popen(argv,cwd=COPY,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT,env=_environment(),start_new_session=True); gd=asyncio.create_task(s.guard(proc)); res={}
        try:
            for _ in range(4000):
                if s.t0 is not None: break
                if proc.poll() is not None: raise RuntimeError('the engine ended before it could play')
                await asyncio.sleep(0.2)
            print('playing',flush=True)
            for x in [float(q) for q in A.get('shots','').split(',') if q]:
                await s.until(x); await s.shot('%05.1f'%x)
            if 'hours' in A or 'moments' in A: await s.stills()
            if g('cost',0):
                await asyncio.sleep(12); v=[]
                for _ in range(80): r=await s.ask('stats'); v.append(r.get('gpu_ms',0)); await asyncio.sleep(0.25)
                res['cost']=[round(q,2) for q in (statistics.median(v[:40]),statistics.median(v[40:]),min(v),max(v))]; print('COST',s.name,res['cost'],flush=True)
            if g('bench',0):
                turns={0:[],1:[]}
                for i in range(10):
                    on=(i%2) if i%4<2 else 1-(i%2); await s.ask('cvar',name=A.get('toggle','sm.Wake'),value=str(on)); await asyncio.sleep(2.5); v=[]
                    for _ in range(14): r=await s.ask('stats'); v.append(r.get('gpu_ms',0)); await asyncio.sleep(0.25)
                    turns[on].append(round(statistics.median(v),2)); print('turn',on,turns[on][-1],flush=True)
                res['gpu_ms']=turns; res['stats']=r
            await s.until(g('secs',20.0)); res['stats']=await s.ask('stats')
        except Exception as e: res['failed']=repr(e)
        finally:
            gd.cancel()
            if s.control and proc.poll() is None:
                try: s.control.write(b'{"id":0,"op":"quit"}\n')
                except OSError: pass
            for _ in range(60):
                if proc.poll() is not None: break
                await asyncio.sleep(.5)
            if proc.poll() is None: s.end(); proc.wait(20)
            server.close(); [v.close() for v in s.video]
        res|={'frames':len(s.frames),'fps':round(len(s.frames)/max(s.frames[-1]-s.frames[0],1e-3),1) if s.frames else 0,'card most':s.most,'says':s.says[:12]}
        json.dump(dict(t=s.frames,skip=len(s.came)-len(s.frames)),open(OUT/(s.name+'.times'),'w')); [json.dump(dict(t=s.other[i],skip=s.before[i]),open(OUT/(s.name+'.'+x+'.times'),'w')) for i,x in enumerate(s.wins) if i]; t=(OUT/(s.name+'.log')).read_text(errors='replace') if (OUT/(s.name+'.log')).exists() else ''
        res['errors']=[x[:260] for x in re.findall(r'^.*(?:Error: |Failed to compile).*$',t,re.M) if 'rror test' not in x][:12]; print(json.dumps(res),flush=True)
if __name__=='__main__': asyncio.run(Run(sys.argv[1],sys.argv[2]).main())
