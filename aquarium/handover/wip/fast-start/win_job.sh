#!/bin/bash
# A heavy program on Windows, on three processors and below normal, paused (with everything it started) while anybody watches an aquarium
# or a screen shows a live picture. (Unreal takes all processors back at its start: there the three shader compilers in the project's Config are the
# limit.) Its output goes to the log file; ends with its exit code.
#   win_job.sh <log> <least GB of free memory> <powershell command>
HERE=$(cd "$(dirname "$0")" && pwd); LOG=$1; NEED=$2; CMD=$3; PIDF=$(mktemp /mnt/c/Users/Greg/sm-aquarium/unreal/FastCook/.job.XXXXXX); cp "$HERE/win_tree.ps1" "$PIDF.ps1"; cd /mnt/c || exit 1
quiet() {                                        # 0: nobody watches. No answer counts as somebody
  [ "$(curl -s -m 3 127.0.0.1:8707/healthz | grep -oE '"viewers": *[0-9]+' | grep -oE '[0-9]+$')" = 0 ] &&
  [ "$(curl -s -m 30 127.0.0.1:8702/api/state | python3 -c 'import json,sys; print(len(json.load(sys.stdin)["sessions"]))' 2>/dev/null)" = 0 ]
}
tree() { [ -s "$PIDF" ] && powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "$PIDF").ps1" "$(cat "$PIDF")" "$1"; }      # Suspend, Resume or Stop the job
free() { powershell.exe -NoProfile -Command "[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB)" | tr -d '\r'; }
until quiet && [ "$(free)" -ge "$NEED" ]; do echo "waiting: watched, or under $NEED GB free"; sleep 15; done
export UE_SDKS_ROOT='C:\Users\Greg\sm-aquarium\toolchain\AutoSDK' WSLENV="UE_SDKS_ROOT:$WSLENV"
powershell.exe -NoProfile -Command "\$me = Get-Process -Id \$PID; \$me.ProcessorAffinity = 0xE0000; \$me.PriorityClass = 'BelowNormal'; [IO.File]::WriteAllText('$(wslpath -w "$PIDF")', \"\$PID\"); $CMD; exit \$LASTEXITCODE" > "$LOG" 2>&1 < /dev/null &
job=$!; held=
# stopped from outside: end the program and all it started, by their own numbers. Paused ones would stay behind for ever (24 Dec: three shader compilers did)
trap 'tree Stop; wait $job; rm -f "$PIDF" "$PIDF.ps1"; exit 143' TERM INT HUP
while kill -0 $job 2>/dev/null; do
  if quiet; then [ -n "$held" ] && tree Resume && held=; elif [ -z "$held" ]; then sleep 2; quiet || { tree Suspend; held=1; }; fi
  sleep 3
done
wait $job; code=$?; rm -f "$PIDF" "$PIDF.ps1"; exit $code
