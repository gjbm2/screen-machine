#!/bin/bash
# ab.sh NAME SCENE "EXTRA ARGS": the aquarium restarted with extra flags, one scene on both Lab screens, settled for 20 s and measured. The env file is put back at once.
cd /home/gjbm2/dev/screen-machine; S=/tmp/claude-1000/s/042304804575/scratchpad; ENVF=deployments/finsbury/services/sm-aquarium.env
for i in $(seq 1 30); do n=$(curl -s -m 5 http://127.0.0.1:8702/api/state | python3 -c "import json,sys;print(len(json.load(sys.stdin)[\"sessions\"]))" 2>/dev/null); [ "$n" = 0 ] && break; sleep 1; done; [ "$n" = 0 ] || { echo "a screen is live"; exit 1; }
cp $ENVF $S/env.keep; python3 - $ENVF "$3" <<'P'
import sys
t=open(sys.argv[1]).read(); a=' --log-level INFO"'; assert t.count(a)==1
open(sys.argv[1],'w').write(t.replace(a,' '+sys.argv[2]+a))
P
timeout 50 scripts/ctl restart aquarium >/dev/null 2>&1; cat $S/env.keep > $ENVF
for i in $(seq 1 20); do curl -s -m 2 http://127.0.0.1:8707/healthz >/dev/null && break; sleep 1; done
W=$(mktemp -d $PWD/logs/two_engine_run/$1.XXXX)
(setsid nohup python3 $S/guard.py $W/guard.log 95 >/dev/null 2>&1 &)
(setsid nohup python3 aquarium/handover/tools/lab_start.py $W $2 ${4:-72} > $W/lab.log 2>&1 &)
for i in $(seq 1 50); do [ "$(tail -n1 $W/guard.log 2>/dev/null | grep -o "'live'" | wc -l)" = 2 ] && break; sleep 1; done; sleep 10
(cd /mnt/c; timeout 40 powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File 'C:\Users\Greg\AppData\Local\Temp\sm-threads\threads.ps1' | tr -d '\r') > $W/threads.txt
echo "== $1 | $2 | $3"; grep -E "^== pid|whole PC" $W/threads.txt; grep -E "^(Background Worker  |Foreground Worker  |GameThread|RenderThread|RHI)" $W/threads.txt | awk '{print $1,$2,$3,$4}' | paste -sd';' | cut -c1-420
python3 - $W/guard.log <<'P'
import re,sys,statistics as st
L=[l for l in open(sys.argv[1]) if l.count("'live'")==2][-14:]
f=[[float(x) for x in re.findall(r"'fps': ([\d.]+)",l)] for l in L]; g=[[float(x) for x in re.findall(r"'gpu_ms': ([\d.]+)",l)] for l in L]
f=[x for x in f if len(x)==2]; g=[x for x in g if len(x)==2]
if f: print('fps',[round(st.median(x[i] for x in f),1) for i in(0,1)],'gpu ms',[round(st.median(x[i] for x in g),1) for i in(0,1)],'n',len(f))
P
grep -E "ABORT" $W/guard.log; grep "engine live" $W/lab.log; echo $W
