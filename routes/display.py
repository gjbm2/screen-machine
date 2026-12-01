from __future__ import annotations
import asyncio
import json
import ast
import os
from pathlib import Path
from flask import Blueprint, jsonify, abort, request
from routes.utils import findfile, find_template_file, dict_substitute, _load_json_once
from routes.display_utils import compute_mask
from overlay_ws_server import send_overlay_to_clients
from utils.logger import log_to_console, info, error, warning, debug, console_logs
from datetime import datetime, timezone
import uuid

# Create Blueprint for mask routes
mask_bp = Blueprint("mask", __name__)

# Store mask state for each destination
mask_states = {}  # {dest_id: bool} - True = mask on, False = mask off

# Manual brightness override: {dest_id: float|None}
# When set, the mask endpoint returns this brightness instead of computing it
brightness_overrides = {}  # {dest_id: float 0.0-1.0}

# Store last output values per screen
_last_output_by_screen = {}  # {dest_id: dict}

# Store last debug output per screen
_last_debug = {}  # {dest_id: str}

def _get_last_output(dest_id: str) -> dict:
    """Get the last output for a destination, initializing if needed."""
    if dest_id not in _last_output_by_screen:
        _last_output_by_screen[dest_id] = {
            "brightness": None,
            "warm_alpha": None,
            "warm_hex": None
        }
    return _last_output_by_screen[dest_id]

# ───────────────────── routes ─────────────────────────────────
@mask_bp.route("/<dest_id>/maskon", methods=["POST"])
def mask_on(dest_id: str):
    """Enable masking for a destination."""
    dests = {dest["id"]: dest for dest in _load_json_once("destination", "publish-destinations.json")}
    if dest_id not in dests:
        warning(f"[mask_on] Destination '{dest_id}' not found in publish-destinations.json")
        abort(404, description=f"Unknown destination '{dest_id}'")
    
    mask_states[dest_id] = True
    debug(f"[mask_on] Enabled masking for '{dest_id}'")
    return jsonify({"status": "enabled", "destination": dest_id})

@mask_bp.route("/<dest_id>/maskoff", methods=["POST"])
def mask_off(dest_id: str):
    """Disable masking for a destination."""
    dests = {dest["id"]: dest for dest in _load_json_once("destination", "publish-destinations.json")}
    if dest_id not in dests:
        warning(f"[mask_off] Destination '{dest_id}' not found in publish-destinations.json")
        abort(404, description=f"Unknown destination '{dest_id}'")
    
    mask_states[dest_id] = False
    debug(f"[mask_off] Disabled masking for '{dest_id}'")
    return jsonify({"status": "disabled", "destination": dest_id})

@mask_bp.route("/<dest_id>/maskstate", methods=["GET"])
def mask_state(dest_id: str):
    """Get the current mask state for a destination."""
    dests = {dest["id"]: dest for dest in _load_json_once("destination", "publish-destinations.json")}
    if dest_id not in dests:
        warning(f"[mask_state] Destination '{dest_id}' not found in publish-destinations.json")
        abort(404, description=f"Unknown destination '{dest_id}'")
    
    # Default to True if not explicitly set
    enabled = mask_states.get(dest_id, True)
    return jsonify({"enabled": enabled, "destination": dest_id})

@mask_bp.route("/<dest_id>/brightness-override", methods=["POST"])
def set_brightness_override(dest_id: str):
    """Set manual brightness override. Body: {brightness: 0.0-1.0}"""
    dests = {dest["id"]: dest for dest in _load_json_once("destination", "publish-destinations.json")}
    if dest_id not in dests:
        abort(404, description=f"Unknown destination '{dest_id}'")
    data = request.get_json() or {}
    brightness = data.get("brightness")
    if brightness is None or not (0.0 <= float(brightness) <= 1.0):
        return jsonify({"error": "brightness must be 0.0-1.0"}), 400
    brightness_overrides[dest_id] = float(brightness)
    debug(f"[brightness-override] Set override for '{dest_id}': {brightness}")
    return jsonify({"status": "override_set", "destination": dest_id, "brightness": float(brightness)})

@mask_bp.route("/<dest_id>/brightness-override", methods=["DELETE"])
def clear_brightness_override(dest_id: str):
    """Clear manual brightness override, returning to automatic."""
    brightness_overrides.pop(dest_id, None)
    debug(f"[brightness-override] Cleared override for '{dest_id}'")
    return jsonify({"status": "override_cleared", "destination": dest_id})

@mask_bp.route("/<dest_id>/brightness-override", methods=["GET"])
def get_brightness_override(dest_id: str):
    """Get current brightness override state."""
    override = brightness_overrides.get(dest_id)
    return jsonify({"destination": dest_id, "override": override, "active": override is not None})

@mask_bp.route("/<dest_id>/mask", methods=["GET"])
def mask(dest_id: str):
    """
    Example:
        GET /api/lobby_tv/mask   →  {"brightness":0.42,"warm_hex":"#F6D0B5",…}
        
    If intensity_cfg.adjust is False or not present, returns a non-masking layer:
        {"brightness":1.0,"warm_hex":"#FFFFFF","warm_alpha":0.0,…}
        
    If masking is disabled for the destination, returns a non-masking layer:
        {"brightness":1.0,"warm_hex":"#FFFFFF","warm_alpha":0.0,…}
    """
    dests = {dest["id"]: dest for dest in _load_json_once("destination", "publish-destinations.json")}
    dest = dests.get(dest_id)
    if not dest:
        warning(f"[mask] Destination '{dest_id}' not found in publish-destinations.json")
        abort(404, description=f"Unknown destination '{dest_id}'")

    # Check for manual brightness override
    if dest_id in brightness_overrides:
        override_val = brightness_overrides[dest_id]
        now_utc = datetime.utcnow().replace(tzinfo=timezone.utc)
        payload = {
            "brightness": override_val,
            "warm_hex": "#FFFFFF",
            "warm_alpha": 0.0,
            "source": "manual_override",
            "timestamp": now_utc.isoformat(timespec="seconds").replace("+00:00", "Z")
        }
        debug(f"[mask] Manual brightness override for {dest_id}: {override_val}")
        return jsonify(payload)

    # Check if masking is disabled for this destination
    if dest_id in mask_states and not mask_states[dest_id]:
        now_utc = datetime.utcnow().replace(tzinfo=timezone.utc)
        payload = {
            "brightness": 1.0,  # No dimming (100% bright)
            "warm_hex": "#FFFFFF",
            "warm_alpha": 0.0,
            "timestamp": now_utc.isoformat(timespec="seconds").replace("+00:00", "Z")
        }
    # Check if this destination has intensity adjustment enabled
    elif not dest.get("intensity_cfg", {}).get("adjust", False):
        now_utc = datetime.utcnow().replace(tzinfo=timezone.utc)
        payload = {
            "brightness": 1.0,  # No dimming (100% bright)
            "warm_hex": "#FFFFFF",
            "warm_alpha": 0.0,
            "timestamp": now_utc.isoformat(timespec="seconds").replace("+00:00", "Z")
        }
    else:
        # If adjustment is enabled, calculate the mask
        lat, lon = mask_latlon(dest["intensity_cfg"])
        screen_cfg = {**dest["intensity_cfg"], "id": dest_id}  # Include screen ID in config
        payload = compute_mask(lat, lon, screen_cfg=screen_cfg)

    # Build debug output with aggressively rounded values
    debug_output = f"Mask values for {dest_id}:"
    if "_debug" in payload:
        # Round warm color to nearest 16 (one hex digit)
        r, g, b = int(payload['warm_hex'][1:3], 16), int(payload['warm_hex'][3:5], 16), int(payload['warm_hex'][5:7], 16)
        r, g, b = round(r/16)*16, round(g/16)*16, round(b/16)*16
        warm_hex = f"#{r:02x}{g:02x}{b:02x}"
        
        debug_output = f"Mask values for {dest_id}: idx={round(payload['_debug']['idx_skewed'], 2)} bright={round(payload['brightness'], 2)} warm={round(payload['warm_alpha'], 2)} bias={round(payload['_debug']['bias'], 1)} power={round(payload['_debug']['power'], 2)} elev={round(payload['_debug']['elev'], 0)} color={warm_hex}"
    else:
        debug_output = f"Mask values for {dest_id}: bright={round(payload['brightness'], 2)} warm={round(payload['warm_alpha'], 2)} color={payload['warm_hex']}"

    # Only output if changed
    if debug_output != _last_debug.get(dest_id):
        debug(debug_output)
        _last_debug[dest_id] = debug_output
    
    # Remove debug info from response
    payload.pop("_debug", None)
    
    return jsonify(payload)

def mask_latlon(icfg: dict) -> tuple[float, float]:
    """A screen's lat/lon for its light curve: its intensity_cfg's own when it names both, else the deployment's
    location (config.INTENSITY_CFG default_lat/default_lon), as lightmask/model.py _dest_latlon does."""
    if "lat" in icfg and "lon" in icfg:
        return float(icfg["lat"]), float(icfg["lon"])
    import config
    return float(config.INTENSITY_CFG["default_lat"]), float(config.INTENSITY_CFG["default_lon"])


def site_address() -> str:
    """The address people reach the app at, printed under the QR on the Alexa overlays (manifest wording
    site_address; finsbury: its public hostname). "" when the site sets none: the overlays leave the line out."""
    try:
        import smconfig
        return smconfig.deployment().words("site_address", "")
    except Exception:                                 # noqa: BLE001 - no deployment: no line
        return ""


def send_overlay(
    html: str,
    screens: list[str] = None,
    duration: int = 5000,
    position: str = None,
    clear: bool = True,
    substitutions=None,
    fadein=0,
    job_id=None,
    with_base=False,
    base=None,
):
    # Only overlay/template files may be read; anything else is literal HTML
    file_path = find_template_file(html)
    if file_path and os.path.exists(file_path):
        with open(file_path, "r", encoding="utf-8") as f:
            html_content = f.read()
    else:
        html_content = html

    # JINJA2 substitution using dict_substitute
    if substitutions:
        try:
            if isinstance(substitutions, str):
                substitutions = ast.literal_eval(substitutions)
            if isinstance(substitutions, dict):
                # Automatically add common contextual substitutions
                from routes.utils import build_schema_subs, get_qr
                auto_subs = build_schema_subs()
                auto_subs['SITE_ADDRESS'] = site_address()
                
                # Add screen-specific contextual substitutions
                if screens and len(screens) > 0:
                    primary_screen = screens[0]
                    auto_subs['QR_BASE64'] = get_qr(publish=primary_screen)
                    auto_subs['SCREEN_NAME'] = primary_screen
                    
                    # Get screen display name from destinations
                    destinations = auto_subs.get('ALL_DESTINATIONS', [])  # This comes from build_schema_subs
                    # Could add more contextual info here
                
                # Merge with provided substitutions (provided ones take precedence)
                final_subs = {**auto_subs, **substitutions}
                final_html = dict_substitute(html_content, final_subs)
            else:
                warning("Substitutions is not a dict, skipping templating")
                final_html = html_content
        except Exception as e:
            error(f"Jinja2 template substitution error: {e}")
            final_html = html_content
    else:
        final_html = html_content

    data = {
        "screens": screens,
        "html": final_html,
        "duration": duration,
        "position": position,
        "substitutions": substitutions,
        "clear": clear,
        "fadein": fadein,
        "job_id": job_id,  # Add job_id to the WebSocket message
        # the caption of the picture being published: the TV shows it once that picture has faded in
        "with_base": bool(with_base),
        # which picture it belongs to (the screen state's still url): the TV waits for exactly that one, so a second
        # change close behind the first can't take the first one's caption (1 Dec)
        **({"base": base} if base else {}),
    }

    if not job_id and not final_html:
        warning("Empty overlay message or missing job_id - skipping")
        return

    log_message = {**data}
    if "html" in log_message and isinstance(log_message["html"], str) and len(log_message["html"]) > 500:
        log_message["html"] = f"{log_message['html'][:500]}... [truncated, {len(data['html'])} chars]"
    debug(f"Sending overlay message: {log_message}")

    # Get the running event loop or create one if needed
    try:
        # Try to get the current event loop
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # The event loop is already running, use run_coroutine_threadsafe
            future = asyncio.run_coroutine_threadsafe(send_overlay_to_clients(data), loop)
            # Optionally wait for the result if needed
            # future.result()
        else:
            # No running loop, we can use asyncio.run
            asyncio.run(send_overlay_to_clients(data))
    except RuntimeError:
        # No event loop in this thread, create a new one
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(send_overlay_to_clients(data))
        loop.close()
    except Exception as e:
        error(f"Error sending overlay: {e}")