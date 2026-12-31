#!/bin/bash
# start.sh — canonical start/stop/status script for Screen Machine
#
# Usage:
#   ./start.sh                  Start all (flask + vite + ngrok)
#   ./start.sh start            Same as above
#   ./start.sh start flask      Start Flask only
#   ./start.sh start vite       Start Vite dev server only
#   ./start.sh start ngrok      Start ngrok tunnel only
#   ./start.sh stop             Stop all
#   ./start.sh stop flask       Stop Flask only
#   ./start.sh stop vite        Stop Vite only
#   ./start.sh stop ngrok       Stop ngrok only
#   ./start.sh restart          Restart all
#   ./start.sh restart flask    Restart Flask only
#   ./start.sh status           Show status of all components
#   ./start.sh status flask     Show status of a single component
#
# Session types: all components use GNU screen sessions.
#   Flask  → screen session "flask"
#   Vite   → screen session "vite"
#   Ngrok  → screen session "ngrok"
#
# Environment variables (optional overrides):
#   NGROK_DOMAIN   — ngrok custom domain (environment, else .env; none: ngrok is skipped)
#   NGROK_PORT     — port to tunnel (default: Flask's, ports.flask in the deployment)
#   SCREEN_MACHINE_MODE — "dev" (default) or "prod"
#
# The deployment (SM_DEPLOYMENT, deployments/README.md) gives Flask's port, and ngrok starts only when its
# capability `ngrok` is on.

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_ROOT"

# ── Defaults ──────────────────────────────────────────────────────────

NGROK_PORT="${NGROK_PORT:-}"   # empty: Flask's port (flask_port below)
MODE="${SCREEN_MACHINE_MODE:-dev}"

# smconfig (stdlib + PyYAML): the repo venv's python if there is one, else python3.
SMPY="$PROJECT_ROOT/.venv/bin/python"; [[ -x "$SMPY" ]] || SMPY=python3
sm() { PYTHONPATH="$PROJECT_ROOT${PYTHONPATH:+:$PYTHONPATH}" "$SMPY" -m smconfig "$@"; }
NGROK_DOMAIN="${NGROK_DOMAIN:-$(sm get env.NGROK_DOMAIN 2>/dev/null || true)}"   # a machine setting: .env

# Flask's port from the deployment (ports.flask); on failure prints smconfig's reason to stderr and returns 1.
flask_port() {
  local out
  out="$(sm get ports.flask 2>&1)" || { echo "$out" >&2; return 1; }
  echo "$out"
}

# ── Helpers ───────────────────────────────────────────────────────────

screen_running() {
  # Returns 0 if the named screen session exists (exact name: "flask" must not match "flask-test")
  screen -ls 2>/dev/null | grep -q "[0-9]\.$1[[:space:]]" 2>/dev/null
}

screen_wipe() {
  screen -wipe >/dev/null 2>&1 || true
}

# Every screen -dmS below runs under `setsid -w`. Spectre runs this script as `wsl.exe ... bash -lc`, and WSL
# sends SIGHUP to that command's process group the moment it exits. A screen server that has not yet left the
# group dies with it: no session, no output, exit 0 (Flask left down by Spectre restarts on 18 and 21 Oct;
# reproduced through Spectre on 21 Oct: 9 of 12 launches died without setsid, 0 of 12 with it).

# The Flask window's console (tracebacks included) is logged here; the previous run is kept as .1
FLASK_CONSOLE_LOG="$PROJECT_ROOT/logs/flask_console.log"

# The server's PID, written by the launch below (the inner sh writes its own PID, then execs python3 in its place), so
# stop_flask kills exactly that process instead of matching command lines.
FLASK_PIDFILE="$PROJECT_ROOT/logs/flask.pid"

flask_pid() {
  # The pidfile's PID, only while that process is still the server (a reused PID is ignored)
  local pid
  [[ -f "$FLASK_PIDFILE" ]] || return 1
  pid="$(cat "$FLASK_PIDFILE" 2>/dev/null)" || return 1
  [[ "$pid" =~ ^[0-9]+$ ]] || return 1
  [[ "$(tr '\0' ' ' 2>/dev/null < "/proc/$pid/cmdline")" =~ ^python3?\ app\.py\ ?$ ]] || return 1
  echo "$pid"
}

# ── Start functions ───────────────────────────────────────────────────

start_flask() {
  screen_wipe
  if screen_running flask; then
    echo "Flask: already running"
    return 0
  fi
  local port
  if ! port="$(flask_port)"; then echo "Flask: FAILED: no deployment (see above); not started" >&2; return 1; fi
  mkdir -p "$PROJECT_ROOT/logs"
  if [[ -f "$FLASK_CONSOLE_LOG" ]]; then mv -f "$FLASK_CONSOLE_LOG" "$FLASK_CONSOLE_LOG.1"; fi
  echo "=== $(date -Is) start.sh start flask ===" >"$FLASK_CONSOLE_LOG"
  # MALLOC_*: Flask's many threads each kept the memory of the 4K pictures they had handled (4.1 GB after seven hours,
  # 24 Dec); two arenas and a mapping of its own for anything over 1 MB hand it back.
  # Killed (137: the kernel, out of memory; 139: a crash), it is started again: on 24 Dec it stayed down 5.5 hours.
  # Any other exit is final. stop_flask ends the screen session, and this loop with it, inside the 5 s.
  setsid -w screen -dmS flask -L -Logfile "$FLASK_CONSOLE_LOG" \
    env MALLOC_ARENA_MAX=2 MALLOC_MMAP_THRESHOLD_=1048576 MALLOC_TRIM_THRESHOLD_=1048576 \
    bash -c "cd '$PROJECT_ROOT' && source .venv/bin/activate && while :; do sh -c 'echo \$\$ > \"$FLASK_PIDFILE\" && exec python3 app.py'; rc=\$?; echo \"=== app.py exited (status \$rc) ===\"; [ \$rc = 137 ] || [ \$rc = 139 ] || break; sleep 5; echo '=== starting it again ==='; done"
  # Wait for :<flask port>/api/health (30 s). If the session dies first, fail with its console tail so the caller sees why.
  local i
  for ((i = 0; i < 60; i++)); do
    if curl -fsS -m 2 -o /dev/null "http://127.0.0.1:$port/api/health" 2>/dev/null; then
      echo "Flask: started (screen session 'flask', :$port healthy; console: logs/flask_console.log)"
      return 0
    fi
    if ((i == 2)); then screen -S flask -X logfile flush 1 >/dev/null 2>&1 || true; fi
    if ((i >= 2)) && ! screen_running flask; then
      echo "Flask: FAILED: app.py exited during start-up. Last console lines (logs/flask_console.log):" >&2
      tail -n 25 "$FLASK_CONSOLE_LOG" >&2
      return 1
    fi
    sleep 0.5
  done
  echo "Flask: started (screen session 'flask'), but :$port/api/health is not answering yet after 30 s; console: logs/flask_console.log"
}

start_vite() {
  if [[ "$MODE" == "prod" ]]; then
    cd "$PROJECT_ROOT"
    # Build into a staging dir and swap atomically so a running Flask never
    # serves a half-written dist/, and a failed build keeps the previous one
    if npx vite build --outDir dist_next --emptyOutDir; then
      rm -rf dist_prev
      if [[ -d dist ]]; then mv dist dist_prev; fi
      mv dist_next dist
      echo "Vite: built frontend into dist/ (served by Flask on :$(flask_port 2>/dev/null || echo "?"); no separate FE server in prod)"
    else
      rm -rf dist_next
      echo "Vite: BUILD FAILED — keeping previous dist/" >&2
    fi
  else
    screen_wipe
    if screen_running vite; then
      echo "Vite: already running"
      return 0
    fi
    setsid -w screen -dmS vite bash -c "cd '$PROJECT_ROOT' && npm run dev"
    echo "Vite: started in DEV mode (screen session 'vite')"
  fi
}

start_ngrok() {
  local rc=0 out port
  out="$(sm enabled ngrok 2>&1)" || rc=$?
  if ((rc == 1)); then
    echo "Ngrok: skipped (capability 'ngrok' is off in this deployment)"
    return 0
  elif ((rc != 0)); then
    echo "Ngrok: FAILED: $out" >&2
    return 1
  fi
  screen_wipe
  if screen_running ngrok; then
    echo "Ngrok: already running"
    return 0
  fi
  if [[ -z "$NGROK_DOMAIN" ]]; then
    echo "Ngrok: skipped (no NGROK_DOMAIN set)"
    return 0
  fi
  port="${NGROK_PORT:-}"
  if [[ -z "$port" ]] && ! port="$(flask_port)"; then echo "Ngrok: FAILED: no deployment (see above)" >&2; return 1; fi
  setsid -w screen -dmS ngrok bash -c "ngrok http --domain=$NGROK_DOMAIN $port"
  echo "Ngrok: started (screen session 'ngrok', domain=$NGROK_DOMAIN, port=$port)"
}

# ── Stop functions ────────────────────────────────────────────────────

stop_flask() {
  # The PID from the pidfile. Fallback for a server started before the pidfile existed: an exact match (-x) on its own
  # command line ("python3 app.py"); a loose -f pattern also hit any shell that merely mentions it (11 Oct).
  local pids
  if ! pids="$(flask_pid)"; then pids="$(pgrep -fx 'python3? app\.py' || true)"; fi
  if [[ -n "$pids" ]]; then
    # shellcheck disable=SC2086
    kill $pids 2>/dev/null || true
    # Wait for it to really exit (up to 20 s): room_service runs inside Flask and stops the Hue stream, show bus and
    # snapshot browser first. Returning early let a following start see the old screen session, say "already running"
    # and start nothing (17 Oct 02:26, Spectre restart: Flask stayed down).
    # shellcheck disable=SC2086
    for _ in $(seq 1 40); do kill -0 $pids 2>/dev/null || break; sleep 0.5; done
    # shellcheck disable=SC2086
    kill -9 $pids 2>/dev/null || true
  fi
  rm -f "$FLASK_PIDFILE"
  screen -S flask -X quit 2>/dev/null || true
  screen_wipe
  echo "Flask: stopped"
}

stop_vite() {
  pkill -f "npm run dev" 2>/dev/null || true
  screen -S vite -X quit 2>/dev/null || true
  screen_wipe
  echo "Vite: stopped"
}

stop_ngrok() {
  pkill -f "ngrok http" 2>/dev/null || true
  screen -S ngrok -X quit 2>/dev/null || true
  screen_wipe
  echo "Ngrok: stopped"
}

# ── Status ────────────────────────────────────────────────────────────

status_component() {
  local name="$1"
  screen_wipe
  if screen_running "$name"; then
    echo "$name: running"
  else
    echo "$name: not running"
  fi
}

status_all() {
  status_component flask
  status_component vite
  status_component ngrok
}

# ── Dispatch ──────────────────────────────────────────────────────────

ACTION="${1:-start}"
TARGET="${2:-all}"

case "$ACTION" in
  start)
    case "$TARGET" in
      flask)  start_flask ;;
      vite)   start_vite ;;
      ngrok)  start_ngrok ;;
      all|"") start_vite; start_flask; start_ngrok ;;  # prod: build before Flask serves it
      *)      echo "Unknown target: $TARGET"; exit 1 ;;
    esac
    ;;
  stop)
    case "$TARGET" in
      flask)  stop_flask ;;
      vite)   stop_vite ;;
      ngrok)  stop_ngrok ;;
      all|"") stop_flask; stop_vite; stop_ngrok ;;
      *)      echo "Unknown target: $TARGET"; exit 1 ;;
    esac
    ;;
  restart)
    case "$TARGET" in
      flask)  stop_flask;  sleep 1; start_flask ;;
      vite)   stop_vite;   sleep 1; start_vite ;;
      ngrok)  stop_ngrok;  sleep 1; start_ngrok ;;
      all|"") stop_flask; stop_vite; stop_ngrok; sleep 1; start_vite; start_flask; start_ngrok ;;
      *)      echo "Unknown target: $TARGET"; exit 1 ;;
    esac
    ;;
  status)
    case "$TARGET" in
      flask|vite|ngrok) status_component "$TARGET" ;;
      all|"")           status_all ;;
      *)                echo "Unknown target: $TARGET"; exit 1 ;;
    esac
    ;;
  *)
    echo "Usage: $0 {start|stop|restart|status} [flask|vite|ngrok|all]"
    exit 1
    ;;
esac
