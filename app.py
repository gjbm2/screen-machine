"""
Main application entry point for the Screen Machine.
Handles route registration, server initialization, and core application setup.
"""

# Standard library imports
import os
import re
import sys
import json
import logging
from threading import Thread
from pathlib import Path

if __name__ == "__main__":               # the real app: it may reach the house (smconfig/devices.py)
    import smconfig.devices
    smconfig.devices.real("flask")

# Third-party imports
from dotenv import load_dotenv
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

# Local imports
from config import (
    ROOT_DIR, STATIC_FOLDER, OUTPUT_DIR, HOST, PORT, DEBUG, WS_PORT,
    API_PREFIX, LOG_LIMIT
)
from utils.logger import log_to_console, info, error, warning, debug, console_logs
from utils.alerts import alert, init_alerting
from utils.alerts import health as alerts_health
from routes.generate import detect_file_type, save_jpeg_with_metadata, save_video_with_metadata
from routes.alexa import process as alexa_process
from routes.utils import encode_image_uploads, encode_reference_urls
from routes.publish_api import publish_api
from routes.generate_api import generate_api
from routes.bucket_api import buckets_bp
from routes.test_buckets_ui import test_buckets_bp
from routes.scheduler_api import scheduler_bp
from routes.test_scheduler_ui import test_scheduler_bp
from routes.simulate_scheduler_ui import simulate_scheduler_handler
from routes.file_api import file_bp
from routes.scheduler import initialize_schedulers_from_disk
from routes.display import send_overlay, mask_bp
from overlay_ws_server import start_ws_server, send_overlay_to_clients
from routes.lightsensor import lightsensor_bp
from routes.audio_utils import audio_bp
from routes.audio_api import audio_api
from routes.admin_api import admin_api, admin_token_ok
from routes.jobs.api import jobs_api
import routes.jobs
from routes.art_tags.api import art_tags_api
import routes.art_tags
from routes.deployment_api import deployment_api
from routes.bakeoff_api import bakeoff_api
from routes.auth.api import auth_api
from routes.api_v1 import api_v1
from routes.screensaver import screensaver_api
from routes.perf_api import perf_api
from routes.screen_notes import screen_notes_api
from routes.show_notes import show_notes_api
import routes.karaoke
import routes.sound
import routes.auth
import smconfig

# Load environment variables
load_dotenv()

# Configure logging
logging.getLogger('werkzeug').setLevel(logging.WARNING)

# Initialize Flask app
app = Flask(__name__, static_folder=STATIC_FOLDER)
CORS(app)

# Add project root to Python path
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

# Set app config
app.config['OUTPUT_DIR'] = OUTPUT_DIR

# Register API blueprints with consistent prefix
app.register_blueprint(publish_api, url_prefix=API_PREFIX)
app.register_blueprint(generate_api, url_prefix=API_PREFIX)
app.register_blueprint(buckets_bp, url_prefix=API_PREFIX)
app.register_blueprint(scheduler_bp, url_prefix=API_PREFIX)
app.register_blueprint(mask_bp, url_prefix=API_PREFIX)
app.register_blueprint(lightsensor_bp, url_prefix=API_PREFIX)
app.register_blueprint(audio_bp)
app.register_blueprint(audio_api, url_prefix=API_PREFIX)
app.register_blueprint(admin_api, url_prefix=API_PREFIX)
app.register_blueprint(jobs_api, url_prefix=API_PREFIX)  # generation jobs + SSE (docs/JOBS.md)
app.register_blueprint(art_tags_api, url_prefix=API_PREFIX)  # AI art tags + tag edits (docs/ART_TAGS.md)
app.register_blueprint(deployment_api, url_prefix=API_PREFIX)  # GET /api/deployment (deployments/README.md)
app.register_blueprint(bakeoff_api, url_prefix=API_PREFIX)  # blind model bake-off page (docs/genai-review/PROJECT_PLAN.md)
app.register_blueprint(auth_api, url_prefix=API_PREFIX)  # Google sign-in (docs/ACCOUNTS.md)
app.register_blueprint(api_v1, url_prefix=API_PREFIX)  # the generation API for apps and agents, /api/v1 (docs/API.md)
app.register_blueprint(screensaver_api, url_prefix=API_PREFIX)  # the Windows screensaver download (tools/screensaver/)
app.register_blueprint(perf_api, url_prefix=API_PREFIX)  # GET /api/perf/gpu: who uses the GPU (utils/gpu_watch.py)
app.register_blueprint(screen_notes_api, url_prefix=API_PREFIX)  # comments on what a screen showed


@app.before_request
def _phone_door_guard():
    """Through the phones' tunnel, the karaoke panel only (routes/phone_door.py)."""
    from routes import phone_door
    return phone_door.guard(request)

app.register_blueprint(show_notes_api, url_prefix=API_PREFIX)  # the owner's verdict on a song's show (the eval reads it)
app.register_blueprint(routes.karaoke.karaoke_api, url_prefix=API_PREFIX)  # karaoke: songs, queue, player (docs/KARAOKE.md)
app.register_blueprint(routes.sound.sound_api, url_prefix=API_PREFIX)  # sound outputs, latency, calibration (docs/SOUND.md)

# Accounts (docs/ACCOUNTS.md): config/auth/gates.yaml decides which API calls need which role; inert until the
# deployment turns accounts on with a Google client ID. after_request sets a new browser's space cookie.
app.before_request(routes.auth.gate)
app.after_request(routes.auth.after_request)

# Register test blueprints (no prefix needed for test routes)
app.register_blueprint(test_buckets_bp)
app.register_blueprint(test_scheduler_bp)

# Register utility blueprints (no prefix needed for utility routes)
app.register_blueprint(file_bp)

# Alerting (Siren): dispatch worker, threading.excepthook, Flask errorhandler.
# Installed before schedulers start so their failures are observable.
init_alerting(app)

# Initialize schedulers from saved states, only when this is the app being run (start.sh: python3 app.py). This loader
# reads the live routes/scheduler/*.json, so a test or a script that imports app would start the real schedulers.
if __name__ != "__main__":
    info("app imported, not run: the live schedulers are not started")
else:
    with app.app_context():
        initialize_schedulers_from_disk()
    # transitions commissioned before the restart and not made (their threads went with the old process)
    from routes.transitions import resume_pending as resume_transitions
    resume_transitions()
    # clips asked for before the restart and not made (likewise: routes/clips_pending.py)
    from routes.clips_pending import resume_pending as resume_clips
    resume_clips()
    # feed items (drafts above all) a schedule took before the restart and hadn't drawn: sent again (notion-bot 059)
    import threading as _threading
    from routes.api_v1.events import redeliver_unmade
    _threading.Timer(5.0, redeliver_unmade).start()

# API Routes
@app.route(f'{API_PREFIX}/health', methods=['GET'])
def api_health():
    """Liveness/health payload; probed by the Deadman watchdog on the media
    server (?probe=deadman) and usable for ad-hoc diagnosis."""
    if request.args.get('probe') == 'deadman':
        alerts_health.note_watchdog_probe()
    return jsonify(alerts_health.build_health())

@app.route(f'{API_PREFIX}/logs', methods=['GET'])
def get_logs():
    """Retrieve recent application logs."""
    limit = request.args.get('limit', default=LOG_LIMIT, type=int)
    return jsonify({"logs": console_logs[-limit:] if limit > 0 else console_logs})

@app.route(f'{API_PREFIX}/log', methods=['POST'])
def add_log():
    """Add a log entry from the frontend."""
    data = request.json
    message = data.get('message', '')
    source = data.get('source', 'frontend')
    
    if message:
        log_entry = log_to_console(message, source=source)
        return jsonify({"status": "success", "log": log_entry})
    
    return jsonify({"status": "error", "message": "No log message provided"}), 400

@app.route(f"{API_PREFIX}/alexa", methods=["POST"])
def alexa_webhook():
    """Handle incoming Alexa webhook requests."""
    if not smconfig.enabled("alexa"):
        warning("[alexa] request refused: alexa is off in this deployment")
        return jsonify({"error": "alexa is off in this deployment"}), 404
    data = request.get_json()
    response_ssml = alexa_process(data)
    
    response = {
        "version": "1.0",
        "response": {
            "outputSpeech": {
                "type": "SSML",
                "ssml": response_ssml
            },
            "shouldEndSession": True
        }
    }
    return jsonify(response)

# Test/Simulation Routes
@app.route("/test-overlay", methods=["POST"])
def test_overlay():
    """Test the overlay functionality with provided data.

    Manual testing aid only; it pushes arbitrary HTML (incl. script) to every
    screen, so it needs the admin bearer token like the other admin tools."""
    if not admin_token_ok(request):
        return jsonify({"error": "unauthorized"}), 401
    data = request.json
    info(f"Data: {data}")
    send_overlay(
        screens=data["screens"],
        html=data["htmlFile"],
        duration=data["duration"],
        position=data["position"],
        substitutions=data["substitutions"],
        clear=data["clear"]
    )
    return {"status": "sent"}

@app.route("/simulate-scheduler", methods=["GET", "POST"])
def simulate_scheduler():
    """Handle scheduler simulation requests."""
    return simulate_scheduler_handler()

# Unknown API paths must 404 as JSON for every method, never fall through to
# the SPA page; Werkzeug matches all real /api rules before this fallback
@app.route(API_PREFIX, defaults={'api_path': ''})
@app.route(f'{API_PREFIX}/<path:api_path>', methods=['GET', 'POST', 'PUT', 'DELETE', 'PATCH'])
def api_not_found(api_path):
    return jsonify({"error": "not found", "path": f'api/{api_path}'}), 404

# Legacy build/ assets: the Android APK lives outside the Vite build and the
# frontend requests it at both /build/sdk/... and /sdk/... paths
@app.route('/build/<path:asset_path>')
def serve_build_asset(asset_path):
    return send_from_directory(str(ROOT_DIR / 'build'), asset_path)

@app.route('/sdk/<path:asset_path>')
def serve_sdk_asset(asset_path):
    return send_from_directory(str(ROOT_DIR / 'build' / 'sdk'), asset_path)

# Static File Serving
@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve(path):
    """Serve static files and handle React frontend routing."""
    # Handle output directory requests
    if path.startswith(f'{OUTPUT_DIR}/'):
        rel = path[len(OUTPUT_DIR)+1:]
        # a stored reference picture (<image>.ref.N) has no extension: say what it is, or the browser downloads it
        if re.search(r"\.ref\.\d+$", rel):
            try:
                with open(os.path.join(OUTPUT_DIR, rel), "rb") as f:
                    head = f.read(12)
            except OSError:
                head = b""
            kind = ("image/jpeg" if head[:3] == b"\xff\xd8\xff" else "image/png" if head[:8] == b"\x89PNG\r\n\x1a\n"
                    else "image/webp" if head[8:12] == b"WEBP" else None)
            return send_from_directory(OUTPUT_DIR, rel, mimetype=kind)
        return send_from_directory(OUTPUT_DIR, rel)

    # Handle React frontend requests
    if path != "" and os.path.exists(app.static_folder + '/' + path):
        if path.endswith('.js'):
            return send_from_directory(app.static_folder, path, mimetype='application/javascript')
        elif path.endswith('.mjs'):
            return send_from_directory(app.static_folder, path, mimetype='application/javascript')
        return send_from_directory(app.static_folder, path)
    else:
        return send_from_directory(app.static_folder, 'index.html')

def _run_ws_server_supervised():
    """The WS server used to run unsupervised: if its asyncio loop died,
    Flask carried on with no overlays, no RunPod progress relay and no lux
    ingestion. Restart it and tell the operator."""
    import time as _time
    while True:
        try:
            start_ws_server()
            alert("ws.server_died",
                  "Overlay WebSocket server exited; restarting in 5s",
                  severity="critical")
        except Exception as e:
            alert("ws.server_died",
                  "Overlay WebSocket server crashed; restarting in 5s",
                  severity="critical", exc=e)
        alerts_health.note_ws_restart()
        _time.sleep(5)

if __name__ == '__main__':
    info(f"Starting websockets server (to listen for front end messages on localhost:{WS_PORT}.")
    ws_thread = Thread(target=_run_ws_server_supervised, daemon=True, name="ws-server")
    ws_thread.start()
    alerts_health.register_ws_thread(ws_thread)

    # Generation jobs: prune old history, fail jobs the last stop orphaned (their RunPod jobs are
    # cancelled in the background). Never blocks or breaks start-up.
    routes.jobs.startup()

    # Art tags: the low-priority tagging queue (docs/ART_TAGS.md); its first sweep (the historic backfill too) runs
    # 60 s after start. Never blocks or breaks start-up.
    try:
        routes.art_tags.startup()
    except Exception as e:
        error(f"art tags could not be started: {e}")

    # Karaoke (docs/KARAOKE.md): the worker that downloads requested songs, fetches their lyrics and removes the lead
    # vocal. Only with the deployment's karaoke capability. Never blocks or breaks start-up.
    try:
        routes.karaoke.start()
    except Exception as e:
        error(f"karaoke could not be started: {e}")

    # Who uses the GPU and the CPU, every 2 s, kept an hour in memory and a day in logs/gpu_watch.jsonl
    # (utils/gpu_watch.py). Does nothing where there is no nvidia-smi. Never blocks or breaks start-up.
    try:
        from utils import gpu_watch

        def _song_name(sid):
            st = routes.karaoke.api._store
            song = st.s["songs"].get(sid) if st is not None else None
            return song.get("title") if song else None

        gpu_watch.start(_song_name)
    except Exception as e:
        error(f"gpu watch could not be started: {e}")

    # Phones on Wi-Fi that keeps them from this machine: a Cloudflare quick tunnel to the karaoke panel (the
    # deployment's phone_tunnel capability; routes/phone_door.py). Never blocks or breaks start-up.
    try:
        from routes import phone_door
        phone_door.start()
    except Exception as e:
        error(f"phone tunnel could not be started: {e}")

    # Room control: room_service on the deployment's ports.room (8700); this app door has no room routes. Where the
    # deployment has services/sm-room.env (finsbury, 29 Nov) it is its own service (scripts/ctl room) and Flask only
    # watches it; else it runs in this process on its own thread and event loop (never blocks start-up: while another
    # room_service holds the port it waits and retries; ROOM_IN_APP=0 turns it off).
    # A deployment with the "room" capability off starts none of room_service, the events bridge or the hints.
    if not smconfig.enabled("room"):
        info("room is off in this deployment: room_service, the room events bridge and room hints are not started")
    else:
        try:
            import room_in_app
            if room_in_app.separate():            # its own service (scripts/ctl room, 29 Nov): watched, not run
                info("room_service runs as its own service (scripts/ctl room); Flask watches its health")
                room_in_app.watch_separate(lambda summary, exc: alert(
                    "room.service_died", summary, severity="error", exc=exc))
            else:
                room_in_app.start_in_background(on_crash=lambda summary, exc: alert(
                    "room.service_died", summary, severity="error", exc=exc))
        except Exception as e:
            error(f"room_service could not be started in the app: {e}")

        # Room -> scheduler: mode, Auto and art/live changes become scheduler events (routes/room_events_bridge.py)
        try:
            from routes.room_events_bridge import start_bridge
            start_bridge()
        except Exception as e:
            error(f"room events bridge could not be started: {e}")

        # Auto off + music or the piano: the room's screens say how to turn Auto on or pick a mode
        # (routes/room_hints.py)
        try:
            from routes.room_hints import start as start_room_hints
            start_room_hints()
        except Exception as e:
            error(f"room hints could not be started: {e}")

    if DEBUG:
        info(f"Starting Flask dev server on port {PORT} (DEBUG)")
        app.run(host=HOST, debug=True, port=PORT, use_reloader=False)
    else:
        from waitress import serve as waitress_serve
        info(f"Starting waitress server on port {PORT}")
        # Generation requests block their worker on external APIs for minutes;
        # the pool must stay large enough that kiosk /output polls never queue.
        # Open connections: waitress's default limit is 100, and a gallery grid's thumbnail burst through Caddy
        # filled it; waitress then stopped accepting and the whole app hung until idle ones timed out (17 Nov
        # 23:11-23:16, ~2 min). 500 stays inside the process's 1024 open files (~180 in use); poll() because
        # select() can't watch descriptors above 1024.
        waitress_serve(app, host=HOST, port=PORT, threads=64, connection_limit=500, asyncore_use_poll=True)
