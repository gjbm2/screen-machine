export XDG_RUNTIME_DIR=/run/user/1000; export SWAYSOCK=$(ls -t /run/user/1000/sway-ipc.*.sock | head -1); M=/opt/kiosk-hdr/bin/swaymsg; cd ~/kiosk-hdr
$M output HDMI-A-1 hdr on; sleep 4
$M -r -t get_outputs | python3 -c "
import json,sys
for o in json.load(sys.stdin): print({k:v for k,v in o.items() if k in ('name','active','current_mode') or 'hdr' in k})"
(cd clips; exec python3 -m http.server 8099 --bind 192.168.1.10 >/tmp/clips-http.log 2>&1) & SRV=$!; sleep 1
echo "north before: $(python3 cdp.py 9222 3 'JSON.stringify({hdr:matchMedia("(dynamic-range: high)").matches,video:matchMedia("(video-dynamic-range: high)").matches,depth:screen.colorDepth})' | grep '=>')"
python3 cdp.py 9222 9 '(async()=>{document.getElementById("hdrtrial")?.remove();const v=document.createElement("video");v.id="hdrtrial";v.muted=true;v.loop=true;v.playsInline=true;v.style.cssText="position:fixed;inset:0;width:100vw;height:100vh;object-fit:contain;background:#000;z-index:2147483647";v.src="http://192.168.1.10:8099/ocean-hdr.mp4";document.body.appendChild(v);try{await v.play()}catch(e){return "play: "+e};await new Promise(r=>setTimeout(r,4000));return JSON.stringify({t:v.currentTime,w:v.videoWidth,h:v.videoHeight,err:v.error&&v.error.message})})()' | grep -E "=>|Failed|error" | cut -c1-300
touch /tmp/hdr-playing; sleep 25
python3 cdp.py 9222 13 '(async()=>{const v=document.getElementById("hdrtrial");const a=v.getVideoPlaybackQuality(),t=performance.now();let n=0,go=true;const f=()=>{n++;go&&requestAnimationFrame(f)};requestAnimationFrame(f);await new Promise(r=>setTimeout(r,10000));go=false;const b=v.getVideoPlaybackQuality(),s=(performance.now()-t)/1000;return JSON.stringify({video_fps:(b.totalVideoFrames-a.totalVideoFrames)/s,dropped:b.droppedVideoFrames-a.droppedVideoFrames,page_fps:n/s})})()' | grep '=>'
timeout 20 grim -s 0.5 -t png -l 1 -o HDMI-A-1 /tmp/hdr-n.png || true; uptime
sleep 12; python3 cdp.py 9222 3 'document.getElementById("hdrtrial").remove();"removed"' | grep '=>'; kill $SRV; rm -f /tmp/hdr-playing
