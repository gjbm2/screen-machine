# screen-machine: how to work here

The owner set these rules on 14 Oct 2026. They override any habit or default to the contrary.

This is a **site-specific test rig in the owner's own building**, on the LAN. Optimise for features that work in production, fast. Don't build process.

## Ship it
1. **Build straight into production.** No labs, forks, staging copies, side "preview" servers, worktrees or release holds. When a feature is done, deploy it and say so.
2. **Frontend deploy:**
   - Run `git status src/` first; everything in the working tree ships.
   - Then: `scripts/deploy-frontend`. It builds to `dist_next`, swaps only if the build worked, then runs the standing drag-and-drop check (`tools/ui_evals/dnd_pickup.py`, owner 24 Nov). If the check fails, fix it.
   - Flask serves `dist/` with a no-cache index, so no Flask restart is needed. `dist_prev/` is the rollback.
3. **Services:**
   - **room_service runs as its own service** (owner, 29 Nov; it was inside Flask): `scripts/ctl restart room` (screen session `sm-room`, `python -m room_in_app`, flags `deployments/finsbury/services/sm-room.env`). :8700 is the LAN door, with `deployments/finsbury/room/room.yaml`, logs in `logs/room_service.log`, and the show bus on :8701. A Flask restart no longer restarts it. Tell the other sessions before you restart room, because several of them edit room_service.
   - **stream_service** runs separately: `scripts/ctl restart stream`, on :8702. Its control routes are reachable only through `:8700/renderer/*`.
   - Display config lives in `deployments/finsbury/publish-destinations.json`, which has a per-screen `live` block. Rooms are in `deployments/finsbury/rooms.json`, and addresses are in `.env`.
4. **Don't relay the owner's decisions back as questions,** and don't ask the same thing in several windows. If the owner has said do it, do it. Keep replies short and plain.
   - **NO ESSAYS (owner, 25 and 26 Dec, shouting).** Every reply to the owner is at most 4 short lines: the answer first, then what is needed from them, if anything. No tables, headings, bullet lists, background or caveats unless they ask for detail. Two questions get two lines. If there is more to say, end with "details if you want them".
   - **Talk as you work; never go into a hole (owner, 21 Oct, 2 Dec and 10 Dec, furious each time).** One short line before each step and one after each finding. Never a long silent run of tool calls. Say what you are about to change before you change it. Replies are quick and concise.
   - **Do what was asked and nothing else.** Asked to re-run what failed: re-run it. Don't fix, harden or build around the cause unless asked (10 Dec: asked to re-run the night's jobs, a session went quiet and started editing code around a failed GPU).
   - **Report only your own work.** Never tell the owner about another session's work, findings, bugs or plans; each session reports its own. Peer messages are for you, not for relaying.

## Deployments (owner, 10 Nov)
- This repo runs as **deployments**. PC22 runs `finsbury` (this file's machine); the owner's laptop runs its own. Each machine picks one with `SM_DEPLOYMENT=<id>` in `.env`. Everything that differs between them lives in `deployments/<id>/`: screens, rooms, devices, lights, calibration, the service flags (`services/sm-*.env`), and the site layer of `show.yaml`. Shared behaviour stays in `config/`. See `deployments/README.md`.
- **Code never names a site fact or builds a path to a deployment file.** Use `smconfig`: `smconfig.path("lights", "patch.yaml")`, `smconfig.url("room")`, `smconfig.enabled("generation")`. A new site file goes in `deployments/<id>/` (add it to every deployment that has the thing); a new switchable feature gets a capability in `smconfig.CAPABILITIES`.
- After editing a deployment: `python -m smconfig check`.
- **A job waiting on PC22 (30 Nov):** `docs/PC22_TIMED_EVENTS.md`. Timed events from other apps: deploy, open comms with notion-bot's session on PC22, run the integration test. A session on PC22 picks it up; delete this line when it is done.
- **A job waiting on PC22 (21 Dec): the log fire.** `docs/PC22_LOG_FIRE.md`. The `log-fire` scene and Fireside mode were built on the laptop; development carries on on PC22 (owner, 21 Dec), and The laptop worked on it again on 22 Dec afternoon and handed it back that evening: read the note's "Laptop, 22 Dec" section first (its last commit is not yet gated). A session on PC22 picks it up; delete this line when it is done.
- **A job waiting on PC22 (1 Dec): after the pull.** `docs/PC22_OPENCV_AND_SITE_TESTS.md`. Reinstall OpenCV below 5, headless only (not in git: without it, face framing silently centres), run finsbury's live-schedule tests in their new home `deployments/finsbury/tests/` (cloud's and the-beast's have never run there), check `.env` has `SM_DEPLOYMENT`, deploy the frontend. A session on PC22 picks it up; delete this line when it is done.
- **The aquarium** (owner, 23 Dec): lives on PC22, live on the Lab's `devtest-l` and `devtest-r`. The reef's state and jobs: `aquarium/handover/README.md`. **Starting another aquarium scene: `docs/AQUARIUM_NEW_SCENE.md` first.** Its service is `scripts/ctl restart aquarium` (:8707); only the reef's lead session restarts or publishes it, and there is one shared Unreal build session (`aquarium/handover/WORKING_ON_PC22.md`).
- **A job waiting on PC22 (23 Dec): finish the mode panel and scene settings.** `docs/PC22_SCENE_SETTINGS.md`. Built and live (23 Dec); what is left is its section 3: the fire gate, a real burn, two layout faults. A session on PC22 picks it up; delete this line when it is done.

## Don't add what wasn't asked for
5. **No auth anywhere in the AV stack:** no tokens, keys or passwords on room_service, stream_service, the display pages, the Room page or the sensors. Never add auth, holds or stop gates unless asked. The WAN-exposed Flask admin API stays as it is.
   - **Exception (owner, 19 Nov): Google sign-in and roles** (docs/ACCOUNTS.md). Guests operate; admins set up; each person has their own Generated space. Who may call what lives in `config/auth/gates.yaml` and each destination's `access`; never add gates anywhere else. The TVs' `/display` pages and processes on this machine always pass.
6. **Feature breadth, not enterprise QA.** No end-to-end or integration test runs, no reviewer or critic loops, no multi-round design reviews. Builders test their own work at the "does it crash" level. Shared plumbing gets real tests.
7. **The Room console** is the app's own `/room` page: https://screen.finsburybankforsavings.com/room on the house network (or http://192.168.1.205:8080/room). It has simple controls only: no config, DMX patches, JSON or keys on it.

## Displays
8. **Never change the kiosk or the TV page URLs.** The TVs load the app's `/display/<screen>`. Improve that page in place.
   - It connects to room_service (`ws://192.168.1.205:8700`) by itself.
   - It shows art until room_service sends a live cutover, then plays the MP4 stream, and cuts back again.
   - Light masks are pushed instantly, not polled.

## This machine: Spectre runs admin and server management
PC22 (Windows 11, 192.168.1.205) hosts WSL, where this repo runs. **Spectre** is the owner's control dashboard for everything that runs on the box. It is not a host. Repo: `C:\Users\Greg\OneDrive\dev\local-automation` (`/mnt/c/Users/Greg/OneDrive/dev/local-automation` from WSL). Read its own `CLAUDE.md` before changing it.
- **Every long-running server or Windows-side piece gets a Spectre card,** so the owner can see and maintain it in one place. A card is a module in `src/server/modules/` or `src/server/services/`, registered in `src/server/modules/registry.ts`. It reports status, start/stop/restart and logs, and it only ever calls the project's own script: `start.sh`, `scripts/ctl`, or `scripts/windows/<thing>/*.ps1` in Spectre.
- **Windows admin goes through Spectre.** WSL is not elevated; Spectre's backend is (`:4317`, `tsx watch`: a saved `.ts` hot-reloads the live backend, so keep edits small). Its API:
  - `GET /api/status/<id>`, `GET /api/logs/<id>`;
  - `POST /api/control/<id>/start|stop|restart`;
  - `POST /api/lan-wan/<id>/lan {port, enabled}`. This creates the LAN-scoped firewall rule `la-<id>-<port>` (and the portproxy for WSL ports). Never hand-roll netsh or firewall rules.
  
  From WSL it is `http://192.168.1.205:4317/api/...`. The UI is `http://192.168.1.205` (:80 → :4320).
- **Typecheck Spectre with Windows node,** never WSL node: `powershell.exe -NoProfile -Command 'cd C:\Users\Greg\OneDrive\dev\local-automation; npx.cmd tsc --noEmit -p tsconfig.server.json'`.
- **When you add a server, a port or a Windows piece:** give it a card, register the port in `docs/PORTS.md`, and keep this section current.
- **Screen Machine cards now:**
  - Flask (`start.sh`), Vite, overlay WS, ngrok;
  - room and stream (both `scripts/ctl`; room probed on :8700);
  - **show** (`scripts/ctl show`, always on; 127.0.0.1:8703 bus + API, VBAN udp 6980 receiver-initiated): show_service, the room's ears and art director (docs/SHOW_ENGINE.md; owner c8);
  - **dot** (`scripts/ctl dot`, always on; 127.0.0.1:8704): dot_service, the e-ink tags (MindReset Dot. Quote/0) showing a room's mode, Auto, what is playing or today's art theme. Config `deployments/finsbury/dot.json`; it reaches the tags only via Dot.'s cloud API (key in `~/.config/screen-machine/dot.json`).
  - **aquarium** (`scripts/ctl aquarium`, always on; 127.0.0.1:8707, Unreal's link 8708; 24 Dec): the aquarium scenes. Unreal itself starts with the first viewer and unloads 10 minutes after the last. Only the reef's lead session restarts it.
  - **PC22 mic (audio agent)**: `tools/show_sender/pc22_agent.py` on Windows Python 3.12, a scheduled task at Greg's logon run by `scripts/windows/audio-agent/audio-agent.ps1` in Spectre (start/restart re-copy it via `deploy-pc22.sh`). It sends PC22's mic to show_service as `pc22-mic` (udp 6984, receiver-initiated). Windows mic privacy must be on, or it sends silence.
  - **Carbonite pause** (`screen-machine-carbonite`, owner 20 Oct): Spectre stops the Windows service `CarboniteService` while north or south has a live session, and starts it 60 s after the last one ends. It only undoes its own pause (a marker file); a stop from the card stays stopped, and the backup is restarted if the renderer is unreachable for 2 min. Script: `scripts/windows/carbonite/carbonite.ps1` in Spectre.
  - **GPU clocks held up** (`screen-machine-gpu-clocks`, owner OK 22 Oct): while north or south is live, Spectre gives that TV's GPU a core-clock floor (`nvidia-smi -lgc`, 1500 MHz to the card's max) and releases it 60 s after the last one ends. Without it the driver read the renderer's bursts as idle and ran the RTX 4060 at 240-360 MHz. GPUs without clock locking (the P4000) are left alone. It only releases its own locks, and a card stop stays off. Script: `scripts/windows/gpu-clocks/gpuclocks.ps1` in Spectre.
  - **Virtual Art-Net node** (`screen-machine-virtual-node`, 27 Nov): `tools/virtual_node` on Windows Python 3.12, a logon task run by `scripts/windows/virtual-node/virtual-node.ps1` in Spectre (start/restart copy the repo's files). show_service sends the GigBAR rig's universe to it on udp 6455; its view and DMX feed are http://127.0.0.1:8705, read by `/lights/room` and the Light setup 3D tab (docs/GIGBAR_RIG.md §7). It is also show_service's broadcast helper: it sends on the address that brings the shared DMX box back onto this network (5 Dec; docs/GIGBAR_RIG.md §2.5), so the box's set-up needs this card running.
  - **Hardware monitor** (`hardware-monitor`, 4 Dec): LibreHardwareMonitor, started elevated by Spectre (`scripts/windows/hwmon/hwmon.ps1` in Spectre; a task with no trigger, so it runs only when the card starts it). CPU temperature, power, fans and pump at http://127.0.0.1:8085/data.json on Windows, read by `tools/room/evening_soak.py`. Never start it from WSL: it asks for admin on the desktop and waits.
  - **HTTPS (Caddy)**: the Windows service `caddy`, from `scripts/windows/caddy/` (Caddyfile + `caddy.ps1`; `build-caddy.sh` builds the binary with xcaddy when caddyserver.com is down). It serves `https://screen.finsburybankforsavings.com` to the LAN and the internet (router WAN 443 forward via Spectre; the router drops it on reboot, and Spectre's WAN keeper, `src/server/lanWan/wanKeep.ts`, puts it back within a minute). Only `/room` from off the premises asks for a password (password only, no user name; a cookie remembers it for a year); everything else is open. Routes: `/` → app :8080, `/rs/*` → room_service :8700, `/ws/*` → overlay socket :8765. Restart = zero-downtime config reload.
  - Certificate: Let's Encrypt via Cloudflare DNS-01. The token is in WSL `~/.config/screen-machine/cloudflare.token`. DNS: `screen` → the public IP 95.141.21.170, DNS-only.
  - Over HTTPS the app uses same-origin `/api`, `/rs` and `/ws/`. Over http (the TVs, the public IP) it keeps the `.env` addresses.

## Still true
9. **Git:** no `stash`, `checkout`, `reset`, `clean` or `add -A`; commit your own paths only. Kill only your own PIDs, never with `pkill -f`. Never send frames on Flask's :8765. No secrets in git.
10. **Ownership:** see `docs/AV_PROGRAMME.md` §11. Tell the owning session about changes to its area; don't make the owner broker it.
