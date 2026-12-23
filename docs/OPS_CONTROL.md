# Ops control: GPU renderer (stream_service), show, dot, aquarium and room management

All servers on PC22's WSL use one pattern: **a project script starts each in a GNU screen session, and a Spectre card calls that script.**

- **Room management** runs as **its own service** (screen session `sm-room`, `scripts/ctl start|stop|restart room`) since 29 Nov, where the deployment has `services/sm-room.env` (finsbury); before that, and without the file, it runs inside the Flask process (`room_in_app.py`).
  Its LAN-only door is :8700 (API/WS, `/renderer/*` and `/show/*` pass-throughs; the Room console is the app's `/room` page); show bus on 127.0.0.1:8701; Art-Net in on udp/6454.
  Spectre card *Screen Machine — Room (in Flask)* probes `:8700/healthz` and `/api/v1/dmx` (Art-Net in, show bus, Hue);
  Start = start Flask; Stop is refused (stop Flask instead). Logs: `logs/room_service.log`. Rollback: `ROOM_IN_APP=0` in `.env` + Flask restart.
- **GPU renderer** (stream_service, :8702) is an on-demand worker in screen session `sm-stream`, run by `scripts/ctl`.
- **show_service** (127.0.0.1:8703) and **dot_service** (127.0.0.1:8704) are always on, in screen sessions `sm-show` and `sm-dot`, run by the same `scripts/ctl` (settings `deployments/finsbury/services/sm-show.env`, `deployments/finsbury/services/sm-dot.env`; Spectre cards `screen-machine-show`, `screen-machine-dot`).
- **The aquarium service** (127.0.0.1:8707, docs/AQUARIUM.md) is in screen session `sm-aquarium`, run by the same `scripts/ctl` where the deployment has the `aquarium` capability (the laptop; settings `services/sm-aquarium.env`). It idles until a screen shows the aquarium, then starts Unreal on Windows by itself and ends it 10 minutes after the last screen leaves; `scripts/ctl stop aquarium` ends both.
  What it is doing: `curl -s 127.0.0.1:8707/api/v1/status` (`engine.missing` says why Unreal cannot start). Unreal's output: `~/.local/state/screen-machine/logs/aquarium_engine.log`. No Spectre card yet.

| Layer | What | Where |
|---|---|---|
| Spectre | *Screen Machine — Live renderer* card: status (`/healthz` + session), Start/Stop/Restart, logs, LAN toggle | `local-automation` `services/screen-machine-stream.ts` (standard `wslService`) |
| Project script | `scripts/ctl start\|stop\|restart\|status\|health\|logs stream` | this repo |
| Settings | `deployments/finsbury/services/sm-stream.env` (owner screen-machine-04) | this repo |
| Network | portproxy `0.0.0.0:8700/8702 -> WSL` + firewall rules `la-screen-machine-{room,stream}-*` scoped to 192.168.1-4.0/24 (never WAN) | Spectre LAN toggles |
| Boot | Flask (+ room) via the Screen Machine group / `scripts/wsl-boot.sh`; renderer optional via the *Live renderer* boot group (`scripts/ctl start all`) | Spectre boot-start |

Ports and owners: `docs/PORTS.md`.

## Commands

```
scripts/ctl status              # room, stream, show, dot, aquarium: running/stopped (+ HOLD if any); exit 0 ok, 3 stopped, 1 unhealthy
scripts/ctl start stream        # refuses (exit 2) if deployments/finsbury/services/sm-stream.env has STREAM_HOLD, or :8702 is taken
scripts/ctl stop stream         # SIGTERM to the pid, then its process group after 15 s; never pkill
scripts/ctl logs stream 200     # ~/.local/state/screen-machine/logs/stream_service.log (show/dot/aquarium likewise)
screen -r sm-stream             # attach (Ctrl-A D to detach)
```

## Notes

- Port comes from `STREAM_PORT`; never put `--port` in `STREAM_ARGS`. Other `KEY=VALUE` lines become env vars.
- A `STREAM_HOLD="owner: reason"` line blocks start/restart until its owner deletes it (`--force` overrides).
- Pre-logon boot: Windows task `\Start WSL Services` runs `~/wsl-autostart.sh`, a shim to `scripts/wsl-boot.sh`
  (prod Flask + ngrok via start.sh, then `scripts/ctl start all`: room, stream, show, dot, aquarium, those that are on; no pkill, no Vite). Previous script: `~/wsl-autostart.sh.bak-20261014`.
- Art-Net: Maestro sends to 192.168.1.205:6454/udp; Windows needs a UDP relay into WSL (portproxy is TCP-only) — pending owner OK.
- Smoke test: `tests/ops/test_ctl.sh` (fake service on 18702; never touches the real session).
