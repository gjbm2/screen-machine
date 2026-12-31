#!/bin/bash
# scenes.sh SCENE...: each in turn on both TVs, no restart between; time to first live picture, then medians over 12 s
S=${S:?a scratch folder}
for x in "$@"; do
 grep -aE "display state" /mnt/c/Users/Greg/monitor-wake-test/display-watch.log | tail -n 1 | grep -q -- "-> 0" && { echo "monitors off: stopped"; exit; }
 bash /home/gjbm2/dev/screen-machine/tools/room/tv_smooth/put.sh aquarium-$x aquarium-$x >/dev/null; sleep ${W:-24}
 python3 - $x <<'P'
import json,sys,time,urllib.request as u,statistics as st
R={}
for _ in range(12):
    for e in json.load(u.urlopen('http://127.0.0.1:8707/api/v1/status',timeout=5))['engines']:
        s=e['stats'] or {}; R.setdefault(e['adapter'],[]).append((s.get('gpu_ms',0),s.get('rt_ms',0),s.get('gt_ms',0),s.get('fps',0),e['resolution'],s.get('vram_mb',0),s.get('encode_ms',0),e['state']))
    time.sleep(1)
for a,v in sorted(R.items()):
    m=lambda i:round(st.median(x[i] for x in v),1)
    print(f"{sys.argv[1]:10} card {a}: gpu {m(0)} rt {m(1)} gt {m(2)} fps {m(3)} (least {min(x[3] for x in v)}) share {sorted(set(x[4] for x in v))} {m(5)} MB enc {m(6)} {v[-1][7]}",flush=True)
P
 for s in north south; do curl -s -m 8 http://127.0.0.1:8700/api/v1/screens/$s-screen/still.jpg -o $S/sc-$x-$s.jpg; done
done
