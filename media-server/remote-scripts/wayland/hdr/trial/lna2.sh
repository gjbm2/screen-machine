P=/opt/kiosk-hdr; export PATH=$P/bin:$PATH; export XDG_RUNTIME_DIR=$(mktemp -d /tmp/lnart-XXXX); chmod 700 $XDG_RUNTIME_DIR; unset SWAYSOCK WAYLAND_DISPLAY DISPLAY
echo 'output * bg #000000 solid_color' > $XDG_RUNTIME_DIR/c
WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 WLR_RENDERER=vulkan nice -n 10 $P/bin/sway --config $XDG_RUNTIME_DIR/c > $XDG_RUNTIME_DIR/sway.log 2>&1 & SW=$!
for i in $(seq 1 20); do sleep 0.3; WD=$(ls $XDG_RUNTIME_DIR | grep -E '^wayland-[0-9]+$' | head -1); [ -n "$WD" ] && break; done; export WAYLAND_DISPLAY=$WD; echo "sway $SW on $WD"
U=http://95.141.21.170:8000/favicon.ico; cd ~/kiosk-hdr
run() { name=$1; port=$2; shift 2; d=$(mktemp -d /tmp/lna-$name-XXXX)
  nice -n 10 $P/chrome/chrome --ozone-platform=wayland --no-first-run --no-default-browser-check --password-store=basic --user-data-dir=$d --remote-debugging-port=$port "$@" "$U" >$d/log 2>&1 & pid=$!
  for i in $(seq 1 30); do sleep 0.5; curl -s -m 1 127.0.0.1:$port/json/list | grep -q '"type": "page"' && break; done; sleep 1.5
  echo "== $name: $(timeout 14 python3 cdp.py $port 7 '(async()=>{const r={};try{const x=await fetch("http://192.168.1.205:8700/healthz");r.fetch=x.status}catch(e){r.fetch=String(e)};return JSON.stringify(r)})()' | grep -E '=>|corsError' | cut -c1-220 | sort -u) | ws: $(timeout 14 python3 cdp.py $port 5 'new WebSocket("ws://192.168.1.205:8700/v1/no-such-thing");1' | grep -oE 'ERR_[A-Z_]+|response code: [0-9]+' | sort -u | tr '\n' ' ')"
  kill $pid; wait $pid 2>/dev/null; sleep 0.5; rm -rf $d; }
run plain 9331 & A=$!
run override 9332 --ip-address-space-overrides=95.141.21.170:8000=local & B=$!
run disabled 9333 --disable-features=LocalNetworkAccessChecks,LocalNetworkAccessChecksWebSockets & C=$!
wait $A $B $C; kill $SW; wait $SW 2>/dev/null; rm -rf $XDG_RUNTIME_DIR /tmp/lna-*
