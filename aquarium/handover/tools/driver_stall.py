"""Does the graphics driver freeze? 75 s of small programs side by side: python3 aquarium/handover/tools/driver_stall.py [names to run alone, e.g. 'driver query']  (24 Dec 2026)
Two half-second encodes and a driver query are all it asks of the cards. Healthy: nothing over 5 s, none failed."""
import subprocess,threading,time,sys
T0=time.time(); R={}
P={'linux program':['/bin/true'],
 'windows program':['/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe','-NoProfile','-Command','exit'],
 'driver query':['/usr/lib/wsl/lib/nvidia-smi','-L'],
 'encode P4000':['ffmpeg','-nostdin','-v','error','-f','lavfi','-i','testsrc2=s=1280x720:r=60:d=0.5','-c:v','h264_nvenc','-gpu','1','-f','null','-'],
 'encode 4060':['ffmpeg','-nostdin','-v','error','-f','lavfi','-i','testsrc2=s=1280x720:r=60:d=0.5','-c:v','h264_nvenc','-gpu','0','-f','null','-']}
P={n:c for n,c in P.items() if len(sys.argv)<2 or n in sys.argv[1:]}
def loop(n,c):
    r=R[n]=[]
    while time.time()-T0<75:
        t=time.time()
        try: ok=subprocess.run(c,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30,cwd='/mnt/c/Users/Greg').returncode==0
        except subprocess.TimeoutExpired: ok=None
        r.append((round(t-T0),round(time.time()-t,1),ok)); time.sleep(1.5)
th=[threading.Thread(target=loop,args=x) for x in P.items()]; [t.start() for t in th]; [t.join() for t in th]
for n,r in R.items():
    d=sorted(x[1] for x in r); print(f'{n:16} {len(r):3} runs, middle {d[len(d)//2]} s, worst {d[-1]} s; slow (over 5 s): {[x for x in r if x[1]>5]}  failed {sum(x[2] is not True for x in r)}')
