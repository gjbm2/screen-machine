from routes.utils import (
    findfile, 
    resolve_runtime_value, 
    dict_substitute, 
    build_schema_subs, 
    get_image_from_target,
    find_destination_by_alexaclosest,
    get_qr,
    _load_json_once,
    get_groups_for_destination,
    get_destinations_for_group
)
from routes.scheduler_utils import (
    get_exported_variables_with_values, 
    throw_event, 
    get_registry_summary, 
    get_events_for_destination, 
    get_next_scheduled_action,
    scheduler_schedule_stacks
)
from config import SCHEDULER_TICK_INTERVAL, SCHEDULER_TICK_BUFFER
# Import modules rather than functions to avoid circular imports
import routes.openai
import routes.generate
import routes.display
import utils.logger
from utils.logger import info, error, warning, debug
import utils
import copy
import json
import os
import re
import time
import threading
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from flask import current_app
# Import logger module rather than individual functions
import utils.logger 
from routes.jobs import get_tracker
from typing import Dict, Any
import uuid
from datetime import datetime
from routes.generate_handler import throw_user_interacting_event, handle_image_generation, async_amimate, async_adapt, async_combine
from routes import room_client
import smconfig
from routes.samsung_utils import device_wake, device_sleep, device_sync

_GENERATION_INTENTS = ("generate_image", "animate", "adapt", "combine")
_ROOM_INTENTS = ("set_mode", "set_auto", "set_listening", "cue_scene", "set_effect")



_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

_SCRIPT_DIR = os.path.join("routes", "scheduler", "scripts")


def _voice_buckets() -> dict:
    """The buckets a voice may name, id -> name: not the hidden or locked ones, nor a person's own cloud."""
    return {d["id"]: d.get("name") or d["id"] for d in _load_json_once("destination", "publish-destinations.json")
            if d.get("has_bucket") and not d.get("hidden") and not d.get("locked") and not d.get("owner")}


def _scripts() -> dict:
    """The scripts Alexa may load (routes/scheduler/scripts/*.json, not the _ ones): name -> the script."""
    out = {}
    for filename in sorted(os.listdir(_SCRIPT_DIR)) if os.path.isdir(_SCRIPT_DIR) else []:
        if filename.endswith(".json") and not filename.startswith("_"):
            try:
                with open(os.path.join(_SCRIPT_DIR, filename)) as f:
                    out[filename[:-5]] = json.load(f)
            except Exception as e:
                warning(f"[alexa] script {filename} unreadable: {e}")
    return out


def _scripts_for_ai(scripts: dict, buckets: dict) -> str:
    """One line per script for the AI choosing one: its name, what it does and the inputs it is loaded with
    (a script's "description" and "inputs"; owner, 25 Nov: "show favourites from library" loads favourites with
    bucket=library)."""
    lines = []
    for name, script in scripts.items():
        line = f"- {name}" + (f": {script['description']}" if script.get("description") else "")
        for var, spec in (script.get("inputs") or {}).items():
            line += f"\n    input data.vars.{var}: {spec.get('description') or var}"
            if spec.get("choices") == "buckets":
                line += "; one of " + ", ".join(f"{i} ({n})" for i, n in buckets.items())
        lines.append(line)
    return "\n".join(lines) or "(none)"


def _script_vars_schema(scripts: dict, buckets: dict) -> dict:
    """data.vars for the AI's answer: every script input, a bucket input as one of the buckets' ids."""
    props = {}
    for script in scripts.values():
        for var, spec in (script.get("inputs") or {}).items():
            props[var] = {"type": "string", "description": spec.get("description") or var}
            if spec.get("choices") == "buckets":
                props[var]["enum"] = list(buckets)
    return {"type": "object", "description": "For load_schedule: the script's inputs, by name.", "properties": props}


def _script_vars(script: dict, said: dict, buckets: dict) -> dict:
    """The inputs the AI heard for a script, as it declares them: a bucket by its id or its name."""
    out = {}
    for var, spec in (script.get("inputs") or {}).items():
        value = str((said or {}).get(var) or "").strip()
        if value and spec.get("choices") == "buckets":
            value = next((i for i, n in buckets.items() if value.lower() in (i.lower(), n.lower())), "")
        if value:
            out[var] = value
    return out


def _day_said(said: str):
    """The date a spoken day means: today (the default), yesterday, the day before yesterday, or the latest such
    weekday (today's own name is today; "last Tuesday" the one before that)."""
    from datetime import timedelta
    today = datetime.now().date()
    s = (said or "").lower()
    if "day before yesterday" in s:
        return today - timedelta(days=2)
    if "yesterday" in s or "last night" in s:
        return today - timedelta(days=1)
    for i, name in enumerate(_WEEKDAYS):
        if name in s:
            back = (today.weekday() - i) % 7
            return today - timedelta(days=back or (7 if "last" in s else 0))
    return today

def Brianize(text: str) -> str:
    # Already contains Brian *and* prosody — leave untouched
    if re.search(r"<voice[^>]+name=['\"]?Brian['\"]?.*?<prosody[^>]*pitch=['\"]?low", text, re.DOTALL):
        return text

    # Already contains Brian but no prosody — add prosody around voice content
    if re.search(r"<voice[^>]+name=['\"]?Brian['\"]?", text):
        return re.sub(
            r"(<voice[^>]+name=['\"]?Brian['\"]?>)(.*?)(</voice>)",
            r"\1<prosody rate='slow'>\2</prosody>\3",
            text,
            flags=re.DOTALL,
        )

    # Contains <speak> but no voice — insert Brian + prosody
    if "<speak>" in text and "</speak>" in text:
        return re.sub(
            r"<speak>(.*?)</speak>",
            r"<speak><voice name='Brian'><prosody rate='slow'>\1</prosody></voice></speak>",
            text,
            flags=re.DOTALL,
        )

    # Plain text — wrap in full SSML
    return f"<speak><voice name='Brian'><prosody rate='slow'>{text}</prosody></voice></speak>"

def alexa_room_screens(closest_screen, subs):
    """Where a room intent acts: the asking device's closest screen, else the alexadefault screens (its room's live
    screens are the targets; room_client.live_targets falls back to the default room's)."""
    if closest_screen:
        return closest_screen
    return [s for s in (subs.get("ALEXA_DEFAULT_SCREENS") or []) if isinstance(s, str)]


def display_variables_overlay(subs, closest_screen=None):
    """Display variables overlay on the closest screen or default screen.
    Returns (var_count, details) tuple with the count of variables and any display details."""
    try:
        from routes.scheduler_utils import get_registry_summary, get_events_for_destination, get_next_scheduled_action
        from routes.scheduler import scheduler_schedule_stacks
        registry_summary = get_registry_summary()
        global_vars = registry_summary.get("global", {}) if registry_summary else {}
        group_vars = registry_summary.get("groups", {}) if registry_summary else {}
        utils.logger.info(f"Found {len(global_vars)} global variables in registry.")
    except Exception as e:
        utils.logger.error(f"Error getting registry summary: {e}")
        global_vars = {}
        group_vars = {}
        registry_summary = {}
    
    details = ""
    target_screen = closest_screen
    
    if not target_screen and "ALEXA_DEFAULT_SCREENS" in subs:
        default_screens = subs["ALEXA_DEFAULT_SCREENS"]
        if default_screens:
            target_screen = default_screens[0]
    
    if target_screen:
        destinations = _load_json_once("destination", "publish-destinations.json")
        screen_name = next(
            (d["name"] for d in destinations if d["id"] == target_screen),
            target_screen  # fallback if not found
        )
        duration = 60
        details = f"I've put more details on {screen_name}."
        
        # Get next scheduled action
        next_action_info = None
        try:
            utils.logger.info(f"Checking next scheduled action for {target_screen}")
            if target_screen in scheduler_schedule_stacks:
                utils.logger.info(f"Found schedule stack for {target_screen}")
                if scheduler_schedule_stacks[target_screen]:
                    current_schedule = scheduler_schedule_stacks[target_screen][-1]
                    utils.logger.info(f"Current schedule for {target_screen}: {current_schedule.get('triggers', [])}")
                    next_action = get_next_scheduled_action(target_screen, current_schedule)
                    utils.logger.info(f"Next action result: {next_action}")
                    if next_action.get("has_next_action"):
                        next_action_info = {
                            "time": next_action["next_time"],
                            "description": next_action["description"],
                            "time_until": next_action["time_until_display"]
                        }
                        utils.logger.info(f"Found next action: {next_action_info}")
                else:
                    utils.logger.info(f"No active schedule found for {target_screen}")
            else:
                utils.logger.info(f"No schedule stack found for {target_screen}")
        except Exception as e:
            utils.logger.error(f"Error getting next action: {e}")
            next_action_info = None
            
        # Get event triggers from current schedule
        events_info = []
        try:
            utils.logger.info(f"Getting event triggers for {target_screen} and related scopes")
            triggers_by_scope = get_event_triggers_for_scope(target_screen)
            
            # Convert to a list format for the overlay
            for scope_name, triggers in triggers_by_scope.items():
                for trigger in triggers:
                    events_info.append({
                        "scope": scope_name,
                        "description": trigger["description"],
                        "event_key": trigger["event_key"],
                        "pub_dest": trigger["pub_dest"]
                    })
            utils.logger.info(f"Found {len(events_info)} event triggers across all scopes")
        except Exception as e:
            utils.logger.error(f"Error getting event triggers: {e}")
            events_info = None
        
        # Prepare substitutions with all sections
        substitutions = {
            'EXPORTED_FRIENDLY_NAMES_WITH_VALUES': {
                **global_vars,
                **{f"{group_name}/{var_name}": var_info 
                   for group_name, group_dict in group_vars.items()
                   for var_name, var_info in group_dict.items()}
            },
            'SCREEN_NAME': screen_name,
            'QR_BASE64': get_qr(publish=target_screen),
            'DURATION': duration
        }
        
        # Add next action if available
        if next_action_info:
            substitutions['NEXT_ACTION'] = next_action_info
            utils.logger.info(f"Added next action to substitutions: {next_action_info}")
            
        # Add available events if any
        if events_info:
            substitutions['AVAILABLE_EVENTS'] = events_info
            utils.logger.info(f"Added event triggers to substitutions: {events_info}")
        
        # Add available scheduler scripts
        import os
        script_dir = os.path.join("routes", "scheduler", "scripts")
        available_scripts = []
        if os.path.exists(script_dir):
            for filename in os.listdir(script_dir):
                if filename.endswith(".json") and not filename.startswith("_"):
                    script_name = filename[:-5]  # Remove .json extension
                    available_scripts.append(script_name)
        substitutions['AVAILABLE_SCHEDULER_SCRIPTS'] = available_scripts
        utils.logger.info(f"Added {len(available_scripts)} available scheduler scripts to overlay: {available_scripts}")
                    
        routes.display.send_overlay(
            html="overlay_schedule.html.j2",
            screens=[target_screen],
            substitutions=substitutions,
            duration=duration * 1000,
            clear=True
        )
    else:
        details = "But I couldn't find a screen to display them on."
    
    var_count = len(global_vars) + sum(len(vars) for vars in group_vars.values())
    throw_user_interacting_event(closest_screen, action_type="info")
    return var_count, details

def get_all_destinations_for_group(scope: str) -> list:
    """
    Given a scope (destination ID, group name, or 'global'), return a list of destination IDs.
    Unlike get_destinations_for_group, this doesn't filter based on has_bucket.
    """
    destinations = _load_json_once("destination", "publish-destinations.json")

    # If scope is 'global', return all destinations
    if scope == "global":
        return [d["id"] for d in destinations]

    # If scope matches a destination ID, return it
    for d in destinations:
        if d["id"] == scope:
            return [scope]

    # Otherwise, treat as group name
    return [
        d["id"] for d in destinations
        if scope in d.get("groups", [])
    ]

def expand_alexa_targets_to_destinations(targets: list) -> list:
    """
    Expand a list of Alexa targets (which can include groups) into individual destination IDs.
    
    Args:
        targets: List of target IDs that can include both individual screens and group names
        
    Returns:
        List of individual destination IDs
    """
    expanded_destinations = []
    
    for target in targets:
        # Use existing get_all_destinations_for_group function which handles
        # individual destinations, groups, and global scope
        target_destinations = get_all_destinations_for_group(target)
        expanded_destinations.extend(target_destinations)
    
    # Remove duplicates while preserving order
    seen = set()
    result = []
    for dest in expanded_destinations:
        if dest not in seen:
            seen.add(dest)
            result.append(dest)
    
    return result

def get_event_triggers_for_scope(target_screen: str) -> dict:
    """Get all available event triggers for a target screen and its related scopes."""
    triggers_by_scope = {}
    utils.logger.debug(f"Starting event trigger collection for {target_screen}")
    
    # First get all groups for this destination
    groups = get_groups_for_destination(target_screen)
    utils.logger.debug(f"Found groups for {target_screen}: {groups}")
    
    # Add the target screen's own scope
    all_destinations = {target_screen}
    
    # Add global scope
    all_destinations.add("global")
    
    # Get all destinations for each group
    for group in groups:
        group_destinations = get_all_destinations_for_group(group)  # Use our new function
        utils.logger.debug(f"Found destinations for group {group}: {group_destinations}")
        all_destinations.update(group_destinations)
    
    utils.logger.debug(f"Total destinations to check: {all_destinations}")
        
    # Now get event triggers for each destination
    for dest in all_destinations:
        utils.logger.debug(f"Checking destination {dest} for event triggers")
        # Skip if no schedule stack
        if dest not in scheduler_schedule_stacks:
            utils.logger.debug(f"No schedule stack found for {dest}")
            continue
        if not scheduler_schedule_stacks[dest]:
            utils.logger.debug(f"Empty schedule stack for {dest}")
            continue
            
        current_schedule = scheduler_schedule_stacks[dest][-1]
        utils.logger.debug(f"Found schedule for {dest}: {current_schedule.get('triggers', [])}")
        dest_triggers = []
        
        for trigger in current_schedule.get("triggers", []):
            if trigger.get("type") == "event" and "value" in trigger:
                event_key = trigger["value"]
                # Skip system events
                if event_key.startswith('_'):
                    utils.logger.debug(f"Skipping system event {event_key} for {dest}")
                    continue
                    
                trigger_actions = trigger.get("trigger_actions", {})
                description = trigger_actions.get("description", event_key)
                
                trigger_info = {
                    "description": description,
                    "event_key": event_key,
                    "pub_dest": dest
                }
                dest_triggers.append(trigger_info)
                utils.logger.debug(f"Added trigger for {dest}: {trigger_info}")
                
        if dest_triggers:
            # Use destination name if available, otherwise ID
            destinations = _load_json_once("destination", "publish-destinations.json")
            dest_name = next(
                (d["name"] for d in destinations if d["id"] == dest),
                dest
            )
            triggers_by_scope[dest_name] = dest_triggers
            utils.logger.debug(f"Added {len(dest_triggers)} triggers for scope {dest_name}")
            
    utils.logger.debug(f"Final triggers by scope: {triggers_by_scope}")
    return triggers_by_scope

def process(data):
    # Re-import logging functions to ensure they're available in this scope
    from utils.logger import info, error, warning, debug
    import time  # Re-import time module to ensure it's available
    
    alexa_intent = data.get("request", {}).get("intent", {}).get("name", "unspecified")
    utterance = data.get("request", {}).get("intent", {}).get("slots", {}).get("utterance", {}).get("value", "unspecified")
    device_id = data.get("context", {}).get("System", {}).get("device", {}).get("deviceId", None)
    closest_screen = find_destination_by_alexaclosest(device_id)
    request_type = data.get("request", {}).get("type", "")

    utils.logger.info(f"========================================================")
    utils.logger.debug(f"device_id: {device_id}")
    utils.logger.info(f"========================================================")

    # == User just said 'Computer, use AI' 
    if request_type == "LaunchRequest":
        
        if closest_screen:
            # Wake the device, and if it was sleeping, give it time to wake up
            if device_wake(closest_screen):
                time.sleep(3)

            destinations = _load_json_once("destination", "publish-destinations.json")
            screen_name = next(
                (d["name"] for d in destinations if d["id"] == closest_screen),
                closest_screen  # fallback if not found
            )
            duration = 60
            details = f"I've put more details on {screen_name}."
            routes.display.send_overlay(
                html="overlay_explain.html.j2",
                screens=[closest_screen],
                substitutions={
                    'SCREEN_NAME': screen_name,
                    'QR_BASE64': get_qr(publish=closest_screen),
                    'DURATION': duration,
                    # Auto, the mic and AI listening, as they are now (owner, 27 Oct)
                    'LISTEN': room_client.listening_state() if room_client.room_on() else None,
                },
                duration=duration * 1000,
                clear=True
            )
        else:
            details = "Or 'use A.I. to ask how big is the moon, and take it from there."
            
        throw_user_interacting_event(closest_screen, action_type="info")     
        response_ssml = Brianize(f"Hello. Try: 'use A.I. to paint a cat'. {details}")
    
    # == User said something specific like 'Computer, use AI to paint a cat' ==
    elif request_type == "IntentRequest":
        utils.logger.info(f"> Alexa intent: {alexa_intent}, utterance: {utterance}, location {closest_screen}")
        
        # Build the subs dictionary
        subs = build_schema_subs()
        subs["ALEXA_CLOSEST_TARGET"] = (
            closest_screen if closest_screen else (subs["ALEXA_DEFAULT_SCREENS"][0] if subs["ALEXA_DEFAULT_SCREENS"] else None)
        )

        # The room (modes, Auto) for the room intents: set_mode, set_auto, cue_scene, set_effect (routes/room_client.py)
        if room_client.room_on():
            room_modes = room_client.modes_cached()
            room_facts = room_client.room_facts()
            # Only voice names reach the AI (owner 18 Oct): short, distinct, set per mode in modes.json / per scene in
            # config/live/voice_names.yaml; a mode or scene without one isn't reachable by voice.
            # (with rooms that have their own modes, theirs too: set_mode routes a name to the room that has it)
            subs["ROOM_MODES"] = ", ".join(room_client.voice_names()) or "(no mode has a voice name)"
            subs["ROOM_SCENES"] = ", ".join(room_client.voice_scenes()) or "(none)"
            subs["ROOM_MODE_CURRENT"] = room_modes.get(room_facts.get("mode"), room_facts.get("mode") or "unknown")
            subs["ROOM_AUTO"] = {True: "on", False: "off"}.get(room_facts.get("auto"), "unknown")
        else:                                       # no room_service in this deployment: nothing to ask it
            subs["ROOM_MODES"] = "(none: the room is off here)"
            subs["ROOM_SCENES"] = "(none)"
            subs["ROOM_MODE_CURRENT"] = "unknown (the room is off here)"
            subs["ROOM_AUTO"] = "unknown"
        
        # Add exported variable friendly names for this screen's scope
        if closest_screen:
            # Get all exported variables for this destination
            exported_vars = get_exported_variables_with_values(closest_screen)
            
            # Extract friendly names and actual names from the exported variables
            exported_var_friendly_names = []
            exported_var_names = []
            friendly_to_var_names = {}  # Map friendly names to actual variable names
            
            for var_name, var_info in exported_vars.items():
                # Add actual variable name
                exported_var_names.append(var_name)
                
                # Add friendly name if available
                if "friendly_name" in var_info:
                    friendly_name = var_info["friendly_name"]
                    exported_var_friendly_names.append(friendly_name)
                    friendly_to_var_names[friendly_name] = var_name
            
            # Add to subs
            subs["EXPORTED_VAR_FRIENDLY_NAMES"] = exported_var_friendly_names
            subs["EXPORTED_VAR_NAMES"] = exported_var_names
            subs["EXPORTED_VARS"] = exported_vars  # Add complete dictionary for maximum flexibility
            subs["FRIENDLY_TO_VAR_NAMES"] = friendly_to_var_names  # Add mapping from friendly names to actual var names
            
            # Add scope mapping for events
            destinations = _load_json_once("destination", "publish-destinations.json")
            scope_mapping = {
                "everywhere": "global",  # Allow "everywhere" as friendly name for global scope
                "global": "global"
            }
            
            # Build set of all groups
            groups = set()
            for dest in destinations:
                groups.update(get_groups_for_destination(dest["id"]))
            
            # Add group names
            for group in groups:
                scope_mapping[group] = group
            
            # Add destination friendly names
            for dest in destinations:
                if "name" in dest:
                    scope_mapping[dest["name"]] = dest["id"]
            
            subs["SCOPE_NAMES"] = scope_mapping
            
            # Get available event triggers from current schedule
            if closest_screen:
                utils.logger.debug(f"Getting event triggers for closest screen: {closest_screen}")
                triggers_by_scope = get_event_triggers_for_scope(closest_screen)
                utils.logger.debug(f"Raw triggers by scope: {triggers_by_scope}")
                
                # Convert to a format suitable for the LLM
                available_triggers = []
                for scope_name, triggers in triggers_by_scope.items():
                    utils.logger.debug(f"Processing triggers for scope {scope_name}: {triggers}")
                    for trigger in triggers:
                        trigger_info = {
                            "scope": scope_name,
                            "description": trigger["description"],
                            "event_key": trigger["event_key"],
                            "pub_dest": trigger["pub_dest"]
                        }
                        available_triggers.append(trigger_info)
                        utils.logger.debug(f"Added trigger info: {trigger_info}")
                        
                subs["AVAILABLE_EVENTS"] = available_triggers
                utils.logger.debug(f"Final available triggers for LLM: {available_triggers}")
            
            utils.logger.debug(f"Added {len(exported_var_friendly_names)} exported var friendly names to subs")
            utils.logger.debug(f"Added {len(exported_var_names)} exported var names to subs")
            utils.logger.debug(f"Added mapping dictionary from friendly names to var names")
        else:
            subs["EXPORTED_VAR_FRIENDLY_NAMES"] = []
            subs["EXPORTED_VAR_NAMES"] = []
            subs["EXPORTED_VARS"] = {}
            subs["FRIENDLY_TO_VAR_NAMES"] = {}
        
        # The scheduler scripts the load_schedule intent may load: what each does and the inputs it takes
        scripts, voice_buckets = _scripts(), _voice_buckets()
        subs["AVAILABLE_SCHEDULER_SCRIPTS"] = list(scripts)
        subs["SCHEDULER_SCRIPTS"] = _scripts_for_ai(scripts, voice_buckets)
        subs["SCRIPT_VARS_SCHEMA"] = _script_vars_schema(scripts, voice_buckets)
        utils.logger.debug(f"Added {len(scripts)} available scheduler scripts to subs: {list(scripts)}")
        
        # Fall back to a default response
        result = None
        response_ssml = "<speak><voice name='Brian'><prosody rate='slow'>I would respond, if I had the will to live.</prosody></voice></speak>"

        # == Select system prompt based on Alexa intent ==
        use_system_prompt = None
        initial_intent = "respond_only"
        match alexa_intent:
            case "repeat":
                result = current_app.config.get("LASTRENDER", None)
                if not result:
                    return Brianize("Nothing to regenerate")
                response_ssml = Brianize("Coming right up.")
            # User wants to get variables
            case "schedule":
                var_count, details = display_variables_overlay(subs, closest_screen)
                response_message = f"I've found {var_count} variables."
                if details:
                    response_message += f" {details}"
                response_ssml = Brianize(response_message)
            case "select_refiner":
                use_system_prompt="alexa-refiner.txt.j2"
            case "cancel":
                total_cancelled = get_tracker().cancel_all()
                if total_cancelled:
                    response_ssml = Brianize(f"{total_cancelled} jobs cancelled.")
                else:
                    response_ssml = Brianize(f"No running jobs.")
            case "undo":
                use_system_prompt="alexa-undo-redo.txt.j2"
            case "redo":
                use_system_prompt="alexa-undo-redo.txt.j2"
            case "set":
                # Setting global or group vars (e.g. theme, style, etc.)
                use_system_prompt="alexa-setvars.txt.j2"
            case "animate":
                use_system_prompt="alexa-animate.txt.j2"
            case "trigger":
                use_system_prompt="alexa-trigger-events.txt.j2"
            case "adapt":
                use_system_prompt="alexa-adapt.txt.j2"
            case "combine":
                use_system_prompt="alexa-combine.txt.j2"
            case "load_schedule":
                use_system_prompt="alexa-load-schedule.txt.j2"
            case "unload_schedule":
                use_system_prompt="alexa-unload-schedule.txt.j2"
            case "mode" | "scene" | "effect" | "add_effect" | "auto" | "listening" | "room":
                use_system_prompt="alexa-room.txt.j2"
            # The room's fixed phrases (no free text to read): straight to the room intents, no triage
            case "next_scene":
                result, response_ssml = {"intent": "cue_scene", "data": {"query": ""}}, Brianize("Another scene. As if it matters.")
            case "clear_effects":
                result, response_ssml = {"intent": "set_effect", "data": {"effect_op": "clear"}}, Brianize("Effects cleared.")
            case "auto_on" | "auto_off":
                on = alexa_intent == "auto_on"
                result = {"intent": "set_auto", "data": {"on": on}}
                response_ssml = Brianize("Auto on. I'm listening. I'm always listening." if on else "Auto off. I've stopped listening.")
            case "ai_on" | "ai_off":
                on = alexa_intent == "ai_on"
                result = {"intent": "set_listening", "data": {"on": on}}
                response_ssml = Brianize("AI listening on. Now something cleverer than you is listening." if on
                                         else "AI listening off. I'll just listen myself, then.")
            case "review_day":
                # replay a day's pictures on the screens, with their transitions (the screens' Replay_day trigger)
                said = data.get("request", {}).get("intent", {}).get("slots", {}).get("day", {}).get("value") or ""
                day = _day_said(said)
                from routes.scheduler_room import REPLAY_DAY, room_group
                rooms = smconfig.rooms()             # the site's default room's screen group gets the trigger
                group = room_group(smconfig.default_room() or "", rooms)
                throw_event(scope=group, key=REPLAY_DAY, payload={"day": day.isoformat()}, ttl="120s")
                when = "today" if day == datetime.now().date() else day.strftime("%A")
                response_ssml = Brianize(f"Replaying {when}'s pictures. Do pay attention.")
            case "which_mode":
                response_ssml = Brianize(f"We're in {subs['ROOM_MODE_CURRENT']} mode, and Auto is {subs['ROOM_AUTO']}.")
            case "sleep":
                response_ssml = Brianize("Goodnight.")
                # Set result to include sleep intent
                result = {"intent": "sleep"}
            case _:
                use_system_prompt="alexa-triage.txt.j2"

        # == Use OpenAI to triage ==
        if use_system_prompt:   
            # Try to get a proper triage (allow OpenAI 8s)
            
            # Add DEBUG logging to trace what's happening
            processed_system_prompt = dict_substitute(use_system_prompt, subs)
            user_prompt_text = f"{alexa_intent} {utterance}"
            schema_json = json.loads(dict_substitute("marvin.schema.json.j2", subs))
            
            utils.logger.debug(f"Using system prompt template: {use_system_prompt}")
            utils.logger.debug(f"User prompt: {user_prompt_text}")
            utils.logger.debug(f"Schema: {json.dumps(schema_json)[:200]}...")
            utils.logger.debug(f"EXPORTED_VAR_FRIENDLY_NAMES: {subs.get('EXPORTED_VAR_FRIENDLY_NAMES', [])}")
            
            try:
                with ThreadPoolExecutor(max_workers=1) as executor:
                    future = executor.submit(
                        routes.openai.openai_prompt,
                        user_prompt=user_prompt_text,
                        system_prompt=processed_system_prompt,
                        schema=schema_json,
                        task="alexa",           # config/llm.yaml: the prompt models on Alexa's short timeout
                    )
                    
                    # Add a try/except block to catch JSON parsing errors
                    try:
                        result = future.result(timeout=7)
                        if isinstance(result, list):     # the model now and then wraps its object in a list
                            result = result[0] if result and isinstance(result[0], dict) else {}
                        utils.logger.debug(f"OpenAI raw response: {str(result)[:500]}...")
                    except json.JSONDecodeError as json_err:
                        utils.logger.error(f"JSON parse error in OpenAI response: {json_err}")
                        utils.logger.error(f"Error location: line {json_err.lineno}, column {json_err.colno}, char {json_err.pos}")
                        raw_result = future.result(timeout=7)  # Get the raw result
                        utils.logger.error(f"Raw problematic JSON: {str(raw_result)[:1000]}...")
                        raise
                    
                response_ssml = result.get("response_ssml", "No response received from pre-processor.")
                current_app.config["LASTRENDER"] = result
            except TimeoutError:
                utils.logger.warning("⚠️ Triage took too long. Returning fallback response.")
                return response_ssml
            except Exception as e:
                utils.logger.warning(f"⚠️ Triage failed: {str(e)}")
                return response_ssml
            
        intent = result.get("intent", "respond_only") if result else initial_intent
        
        #info(f"> processed object: {result}")
        #info(f"> intent: {intent}; response_ssml: {response_ssml}")    

        # Generation (generate, animate, adapt, combine) needs the deployment's "generation" capability
        if intent in _GENERATION_INTENTS and not smconfig.enabled("generation"):
            utils.logger.warning(f"[alexa] {intent} refused: generation is off in this deployment")
            response_ssml = Brianize("Making pictures is switched off here.")
            intent = "respond_only"

        # The room intents need the deployment's "room" capability (room_service)
        if intent in _ROOM_INTENTS and not room_client.room_on():
            utils.logger.warning(f"[alexa] {intent} refused: {room_client.ROOM_OFF}")
            response_ssml = Brianize("The room controls are switched off here.")
            intent = "respond_only"

        # == After processing the intent, we can handle the result ==
        match intent:
            # User wants to set a exported variable
            case "set_variable":
                # Handle setting variables
                var_data = result.get("data", {})
                var_name = var_data.get("var_name")  # This is now the actual variable name, not the friendly name
                var_value = var_data.get("value")
                
                utils.logger.debug(f"Set variable intent data: var_name={var_name}, var_value={var_value}, type={type(var_value)}")
                
                if var_name and var_value is not None and closest_screen:
                    utils.logger.info(f"Setting variable '{var_name}' to '{var_value}' on screen '{closest_screen}'")
                    
                    # Import the utility functions
                    from routes.scheduler_utils import set_exported_variable, set_context_variable
                    
                    # Find the export name in the registry if this is an exported variable
                    export_name = None
                    for export_var, info in subs["EXPORTED_VARS"].items():
                        if export_var == var_name:
                            export_name = export_var
                            utils.logger.debug(f"Found exported variable: {export_name}")
                            break
                    
                    if export_name:
                        # This is an exported variable, set it through the registry
                        set_result = set_exported_variable(export_name, var_value)
                        utils.logger.info(f"Updated exported variable '{export_name}': {set_result['status']}")
                    else:
                        # This is a regular context variable for the current destination
                        set_result = set_context_variable(closest_screen, var_name, var_value)
                        utils.logger.info(f"Set context variable '{var_name}': {set_result['status']}")
                else:
                    utils.logger.warning(f"Failed to set variable: var_name={var_name}, var_value={var_value}, screen={closest_screen}")
                    response_ssml = Brianize("I couldn't understand which variable to set.")
                        
                if var_name and var_value is not None:
                    # Display updated variables after setting
                    var_count, overlay_details = display_variables_overlay(subs, closest_screen)
            # User wants to trigger an event
            case "trigger":
                event_data = result.get("data", {})
                event_key = event_data.get("event_key")
                scope = event_data.get("scope", closest_screen)  # Default to closest screen's pub_dest
                
                utils.logger.debug(f"Trigger event intent data: event_key={event_key}, scope={scope}")
                
                if event_key:
                    utils.logger.info(f"Triggering event '{event_key}' with scope {scope}")
                    
                    # Calculate wait time to ensure one full scheduler tick plus buffer
                    wait_time = f"1s"
                    
                    # First throw a very short user_interacting event to clear any existing wait conditions
                    utils.logger.info(f"Throwing clearing event for {scope}")
                    throw_user_interacting_event(scope, action_type="clear_wait", wait_time=wait_time)
                    
                    # Wait for at least one full scheduler tick plus buffer
                    time.sleep(SCHEDULER_TICK_INTERVAL + SCHEDULER_TICK_BUFFER)
                    
                    # Now throw the actual requested event
                    utils.logger.info(f"Now throwing requested event '{event_key}' for {scope}")
                    throw_event(scope=scope, key=event_key)
                else:
                    response_ssml = Brianize("I couldn't understand which event to trigger.")
            # User wants to load a scheduler script
            case "load_schedule":
                from routes.scheduler_utils import load_schedule_on_stack
                
                script_data = result.get("data") or {}
                script_name = script_data.get("script_name")
                targets = script_data.get("targets") or ([subs["ALEXA_CLOSEST_TARGET"]] if subs.get("ALEXA_CLOSEST_TARGET") else [])
                
                utils.logger.debug(f"Load schedule intent data: script_name={script_name}, targets={targets}, vars={script_data.get('vars')}")
                
                if script_name and targets:
                    # Expand groups to individual destinations
                    expanded_targets = expand_alexa_targets_to_destinations(targets) if targets else []
                    
                    if script_name in scripts:
                        schedule_data = scripts[script_name]
                        # the inputs it was asked for ("favourites from library": bucket=library)
                        script_vars = _script_vars(schedule_data, script_data.get("vars"), voice_buckets)
                        from routes.bucketer import load_meta
                        empty = [voice_buckets[v] for k, v in script_vars.items()
                                 if (schedule_data.get("inputs") or {}).get(k, {}).get("choices") == "buckets"
                                 and not load_meta(v).get("favorites")]
                        if empty:
                            expanded_targets = []
                            response_ssml = Brianize(f"{empty[0]} has no favourites yet. Star some first. Then ask me again.")
                        
                        success_count = 0
                        error_count = 0
                        
                        for target in expanded_targets:
                            try:
                                # Use proper stack-based loading
                                result = load_schedule_on_stack(target, copy.deepcopy(schedule_data), script_vars)
                                if result["status"] == "success":
                                    success_count += 1
                                    utils.logger.info(f"Successfully loaded schedule '{script_name}' on {target} (stack size: {result['stack_size']}, inherited vars: {result['inherited_vars']})")
                                else:
                                    error_count += 1
                                    utils.logger.error(f"Error loading schedule on {target}: {result['message']}")
                            except Exception as e:
                                error_count += 1
                                utils.logger.error(f"Exception loading schedule on {target}: {str(e)}")
                        
                        # Generate response based on results
                        if empty:
                            pass
                        elif success_count > 0 and error_count == 0:
                            if success_count == 1:
                                response_ssml = Brianize(f"Loaded {script_name} schedule successfully.")
                            else:
                                response_ssml = Brianize(f"Loaded {script_name} schedule on {success_count} screens.")
                        elif success_count > 0:
                            response_ssml = Brianize(f"Loaded {script_name} on {success_count} screens, but {error_count} failed.")
                        else:
                            response_ssml = Brianize(f"Failed to load {script_name} schedule.")
                    else:
                        response_ssml = Brianize(f"Could not find schedule script {script_name}.")
                else:
                    response_ssml = Brianize("I couldn't understand which schedule to load.")
            # User wants to unload a scheduler script
            case "unload_schedule":
                from routes.scheduler_utils import unload_schedule_from_stack
                
                unload_data = result.get("data") or {}
                targets = unload_data.get("targets") or ([subs["ALEXA_CLOSEST_TARGET"]] if subs.get("ALEXA_CLOSEST_TARGET") else [])
                
                utils.logger.debug(f"Unload schedule intent data: targets={targets}")
                
                if targets:
                    # Expand groups to individual destinations
                    expanded_targets = expand_alexa_targets_to_destinations(targets) if targets else []
                    
                    success_count = 0
                    error_count = 0
                    protected_count = 0
                    
                    for target in expanded_targets:
                        try:
                            # Use proper stack-based unloading
                            result = unload_schedule_from_stack(target)
                            
                            if result["status"] == "success":
                                success_count += 1
                                if result.get("scheduler_stopped", False):
                                    utils.logger.info(f"Successfully unloaded last schedule from {target} and stopped scheduler")
                                else:
                                    utils.logger.info(f"Successfully unloaded schedule from {target} (stack size: {result['stack_size']})")
                            elif "cannot be unloaded" in result["message"].lower() or "prevent_unload" in result["message"]:
                                protected_count += 1
                                utils.logger.info(f"Schedule on {target} is protected from unloading: {result['message']}")
                            else:
                                error_count += 1
                                utils.logger.error(f"Error unloading schedule from {target}: {result['message']}")
                        except Exception as e:
                            error_count += 1
                            utils.logger.error(f"Exception unloading schedule from {target}: {str(e)}")
                    
                    # Generate response based on results
                    if success_count > 0 and error_count == 0 and protected_count == 0:
                        if success_count == 1:
                            response_ssml = Brianize("Schedule unloaded successfully.")
                        else:
                            response_ssml = Brianize(f"Unloaded schedules from {success_count} screens.")
                    elif protected_count > 0:
                        if protected_count == len(expanded_targets):
                            response_ssml = Brianize("Current schedules are protected and cannot be unloaded.")
                        else:
                            response_ssml = Brianize(f"Unloaded {success_count} schedules, but {protected_count} are protected.")
                    elif success_count > 0:
                        response_ssml = Brianize(f"Unloaded {success_count} schedules, but {error_count} failed.")
                    else:
                        response_ssml = Brianize("Failed to unload schedules.")
                else:
                    response_ssml = Brianize("I couldn't determine which screens to unload from.")
            # The room: mode, Auto, the live scene, the live effects (room_service decides; it may refuse)
            case "set_mode":
                want = (result.get("data") or {}).get("mode") or ""
                # the asker's room first if it has its own modes, then the site, then the one room that has the name
                # (no such rooms, every deployment until one opts in: the site, exactly as before)
                zone = None
                if room_client.zones():
                    key, zone = room_client.resolve_voice_mode(want, alexa_room_screens(closest_screen, subs))
                    want = key or want
                ok, detail = room_client.set_mode(want, source="voice", reason=f"Alexa: {utterance}",
                                                  **({"room": zone} if zone else {}))
                if not ok:
                    response_ssml = Brianize(f"The room didn't change mode. {detail}.")
            case "set_auto":
                on = (result.get("data") or {}).get("on")
                if isinstance(on, bool):
                    ok, detail = room_client.set_auto(on)
                    if not ok:
                        response_ssml = Brianize(f"Auto didn't change. {detail}.")
                else:
                    response_ssml = Brianize("Auto on, or auto off? I can't do both.")
            case "set_listening":
                on = (result.get("data") or {}).get("on")
                if isinstance(on, bool):
                    ok, detail = room_client.set_listening(on)
                    if not ok:
                        response_ssml = Brianize(f"AI listening didn't change. {detail}.")
                else:
                    response_ssml = Brianize("AI listening on, or off? Make up your mind.")
            case "cue_scene":
                # By voice name only (config/live/voice_names.yaml); a named pick pauses the director's own scene
                # changes on those screens until "change the scene" or a mode change (owner 18 Oct).
                query = ((result.get("data") or {}).get("query") or "").strip()
                screens = room_client.live_targets(alexa_room_screens(closest_screen, subs))
                preset = room_client.resolve_voice_scene(query) if query else None
                if not screens:
                    response_ssml = Brianize("Nothing is live. Put a mode with live screens on first.")
                elif query and preset is None:
                    named = ", ".join(room_client.voice_scenes())
                    response_ssml = Brianize((f"The scenes I know by name are: {named}. " if named else "")
                                             + "Or say: change the scene.")
                else:
                    if preset:                      # a named pick: on each screen
                        fails = [d for sid in screens for ok, d in [room_client.pick_scene(sid, preset)] if not ok or d]
                    else:                           # "change the scene": once per room, not once per screen
                        fails = room_client.next_scene_rooms(screens)
                    if fails:
                        response_ssml = Brianize(f"The scene didn't change. {fails[0]}.")
            case "set_effect":
                data = result.get("data") or {}
                query, op = (data.get("query") or "").strip(), data.get("effect_op") or "replace"
                screens = room_client.live_targets(alexa_room_screens(closest_screen, subs))
                preset = room_client.find("effects", query) if query and op != "clear" else None
                if not screens:
                    response_ssml = Brianize("Nothing is live, so there are no effects to change.")
                elif op != "clear" and preset is None:
                    response_ssml = Brianize(f"I couldn't find an effect like {query}.")
                else:
                    fails = []
                    for sid in screens:
                        stack = [] if op == "clear" else (room_client.effects(sid) if op == "add" else [])
                        if preset:
                            stack = stack + [preset["name"]]
                        ok, d = room_client.set_effects(sid, stack[-6:])
                        if not ok:
                            fails.append(d)
                    if fails:
                        response_ssml = Brianize(f"The effects didn't change. {fails[0]}.")
            # User wants to animate a screen
            case "animate": 
                # Fetch relevant image inputs
                targets = result.get("data", {}).get("targets", []) if isinstance(result.get("data", {}).get("targets"), list) else []
                # Expand groups to individual destinations
                expanded_targets = expand_alexa_targets_to_destinations(targets) if targets else []
                async_amimate(targets = expanded_targets, obj = result, source = "alexa")
            
                # Throw a user_interacting event for animation with 30m wait
                for dest in expanded_targets:
                    throw_user_interacting_event(dest, action_type="animate")
                
            # User wants to adapt/modify an existing image
            case "adapt":
                # Fetch relevant image inputs and process adaptation
                targets = result.get("data", {}).get("targets", []) if isinstance(result.get("data", {}).get("targets"), list) else []
                if not targets:
                    # Default to closest screen if no targets specified
                    targets = [closest_screen] if closest_screen else []
                # Expand groups to individual destinations
                expanded_targets = expand_alexa_targets_to_destinations(targets) if targets else []
                async_adapt(targets=expanded_targets, obj=result, source="alexa")
                
                # Throw user_interacting event for adaptation on all targets
                for target in expanded_targets:
                    throw_user_interacting_event(target, action_type="generate")
    
            # User wants to combine images from two targets
            case "combine":
                # Fetch relevant image inputs and process combination
                targets = result.get("data", {}).get("targets", []) if isinstance(result.get("data", {}).get("targets"), list) else []
                if not targets:
                    # Default to closest screen if no targets specified
                    targets = [closest_screen] if closest_screen else []
                
                # Expand groups to individual destinations
                expanded_targets = expand_alexa_targets_to_destinations(targets) if targets else []
                
                # For combine, we need exactly 2 targets
                if len(expanded_targets) < 2:
                    # Fill in with closest screen if needed
                    if closest_screen and closest_screen not in expanded_targets:
                        expanded_targets.append(closest_screen)
                
                # Limit to first 2 targets for combination
                combine_targets = expanded_targets[:2]
                
                # Validate we have exactly 2 targets
                if len(combine_targets) >= 2:
                    async_combine(targets=combine_targets, obj=result, source="alexa")
                    
                    # Throw user_interacting event for combination on both targets
                    for target in combine_targets:
                        throw_user_interacting_event(target, action_type="generate")
                else:
                    # Graceful failure - override response_ssml with helpful guidance
                    utils.logger.warning(f"Combine: insufficient targets ({len(combine_targets)}) for combination")
                    available_targets = ", ".join(subs.get("ALEXA_TARGETS", []))
                    response_ssml = Brianize(f"I need exactly two targets to combine images. Try something like 'combine north screen and south screen' or specify a group with at least two screens. Available targets: {available_targets}.")
    
            case "generate_image":
                # Ensure we're using the currently selected refiner
                result.setdefault("data", {})["refiner"] = current_app.config.get("REFINER", "Enrich")
                if not result.get("data", {}).get("prompt"):
                    result["data"]["prompt"] = f"{alexa_intent} {utterance}"        

                # Throw user_interacting event if we have targets
                targets = result.get("data", {}).get("targets", [])
                if isinstance(targets, list) and targets:
                    # Expand groups to individual destinations
                    expanded_targets = expand_alexa_targets_to_destinations(targets)
                    # Update the result with expanded targets
                    result["data"]["targets"] = expanded_targets
                    for target in expanded_targets:
                        throw_user_interacting_event(target, action_type="generate")
                elif closest_screen:
                    # Use closest screen if no targets specified
                    throw_user_interacting_event(closest_screen, action_type="generate")

                # Run the refinement + generation flow in background
                threading.Thread(
                    target=handle_image_generation,
                    kwargs={
                        "input_obj": result,
                        "source": "alexa"
                    }
                ).start()
            # Handle sleep command in background
            case "sleep":
                if closest_screen:
                    def sleep_screens():
                        # Get all groups for the closest screen
                        groups = get_groups_for_destination(closest_screen)
                        if groups:
                            # Get all destinations in those groups
                            destinations = _load_json_once("destination", "publish-destinations.json")
                            # Find all screens in the same groups that have an IP address
                            target_screens = [
                                d["id"] for d in destinations
                                if any(g in d.get("groups", []) for g in groups)
                                and d.get("ip-address")  # Only include screens with an IP address
                            ]
                            # Send sleep command to all target screens
                            for screen in target_screens:
                                device_sleep(screen)
                        else:
                            # If no groups found, just sleep the closest screen
                            device_sleep(closest_screen)
                    
                    # Run sleep commands in background
                    threading.Thread(target=sleep_screens).start()
            # User wants to undo previous image(s)
            case "undo":
                from routes.publish_utils import undo_for_targets
                
                targets = result.get("data", {}).get("targets", []) if isinstance(result.get("data", {}).get("targets"), list) else []
                if not targets:
                    # Default to closest screen if no targets specified
                    targets = [closest_screen] if closest_screen else []
                
                # Expand groups to individual destinations
                expanded_targets = expand_alexa_targets_to_destinations(targets) if targets else []
                
                if expanded_targets:
                    undo_result = undo_for_targets(expanded_targets)
                    
                    if undo_result.get("overall_success"):
                        success_count = undo_result.get("success_count", 0)
                        error_count = undo_result.get("error_count", 0)
                        
                        if error_count == 0:
                            if success_count == 1:
                                response_ssml = Brianize("Reverted to the previous image.")
                            else:
                                response_ssml = Brianize(f"Reverted {success_count} screens to their previous images.")
                        else:
                            response_ssml = Brianize(f"Reverted {success_count} screens, but {error_count} failed.")
                    else:
                        # Check for common error patterns
                        results = undo_result.get("results", {})
                        if results and all("No history available" in r.get("error", "") for r in results.values()):
                            response_ssml = Brianize("No previous images to revert to.")
                        elif results and all("Already at oldest image" in r.get("error", "") for r in results.values()):
                            response_ssml = Brianize("Already showing the oldest images.")
                        else:
                            response_ssml = Brianize("Cannot undo at this time.")
                else:
                    response_ssml = Brianize("No screens available for undo.")
            
            # User wants to redo previously undone image(s)
            case "redo":
                from routes.publish_utils import redo_for_targets
                
                targets = result.get("data", {}).get("targets", []) if isinstance(result.get("data", {}).get("targets"), list) else []
                if not targets:
                    # Default to closest screen if no targets specified
                    targets = [closest_screen] if closest_screen else []
                
                # Expand groups to individual destinations
                expanded_targets = expand_alexa_targets_to_destinations(targets) if targets else []
                
                if expanded_targets:
                    redo_result = redo_for_targets(expanded_targets)
                    
                    if redo_result.get("overall_success"):
                        success_count = redo_result.get("success_count", 0)
                        error_count = redo_result.get("error_count", 0)
                        
                        if error_count == 0:
                            if success_count == 1:
                                response_ssml = Brianize("Moved forward to the next image.")
                            else:
                                response_ssml = Brianize(f"Moved {success_count} screens forward to their next images.")
                        else:
                            response_ssml = Brianize(f"Moved {success_count} screens forward, but {error_count} failed.")
                    else:
                        # Check for common error patterns
                        results = redo_result.get("results", {})
                        if results and all("No history available" in r.get("error", "") for r in results.values()):
                            response_ssml = Brianize("No images to redo.")
                        elif results and all("Already at newest image" in r.get("error", "") for r in results.values()):
                            response_ssml = Brianize("Already showing the newest images.")
                        else:
                            response_ssml = Brianize("Cannot redo at this time.")
                else:
                    response_ssml = Brianize("No screens available for redo.")
            
            # User wants to change the refiner
            case "change_refiner":
                # Just switch to a new refiner
                refiner = result.get("data", {}).get("refiner", None)
                # Now match it to the json possibles
                new_refiner = resolve_runtime_value("refiner", refiner, "system_prompt")
                current_app.config["REFINER"] = new_refiner
                utils.logger.info(f"Heard {refiner} -> corrected refiner: {current_app.config.get("REFINER")}")
    else:
        response_ssml = Brianize("Sorry, I can't help with that.")
    
    return response_ssml


