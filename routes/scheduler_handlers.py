# === Handler functions for scheduler ===

from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from utils.logger import info, error, debug, warning
import random
import json
from routes.scheduler_utils import log_schedule, scheduler_contexts_stacks, get_next_scheduled_action as get_next_action, process_jinja_template
from routes.service_factory import get_generation_service, get_animation_service, get_display_service
from routes.utils import dict_substitute, build_schema_subs, get_qr
from routes.samsung_utils import device_sleep, device_wake, device_sync, device_standby
from routes.bucketer import purge_bucket as bucketer_purge_bucket, _append_to_bucket
import routes.openai
from time import time
import os
from routes.publisher import publish_to_destination
import uuid
import re
from pathlib import Path
import traceback
import smconfig

# Maximum number of items to keep in history variables
MAX_HISTORY_SIZE = 20

def handle_random_choice(instruction, context, now, output, publish_destination):
    var = instruction["var"]
    choice = random.choice(instruction["choices"])
    context["vars"][var] = choice
    msg = f"Randomly chose '{choice}' for var '{var}'."
    log_schedule(msg, publish_destination, now, output)
    return False

def _generation_refused(action, publish_destination, now, output):
    """True (and logged) when the deployment has generation off: generate and animate are then refused."""
    if smconfig.enabled("generation"):
        return False
    msg = f"{action} refused: generation is off in this deployment"
    warning(f"[scheduler] {publish_destination}: {msg}")
    log_schedule(msg, publish_destination, now, output)
    return True


def _mark_generated(image_paths, bucket, tags, metadata, publish_destination, now, output):
    """Give each picture a generation made the schedule's tags (kept through the AI tagging pass, as a person's are)
    and, when asked, extra sidecar keys. A path that isn't a bucket file with a sidecar is left alone."""
    if isinstance(tags, str):
        tags = [t for t in re.split(r"[,\s]+", tags) if t]
    tags = [t for t in (tags or []) if isinstance(t, str) and t.strip()]
    extra = {k: v for k, v in (metadata or {}).items()} if isinstance(metadata, dict) else {}
    if not image_paths or not (tags or extra):
        return
    from routes.art_tags import sidecar
    from routes.bucketer import bucket_path
    from routes.utils import sidecar_path
    marked = 0
    for path in image_paths:
        media = Path(str(path))
        if not media.is_absolute() and not media.exists():
            media = bucket_path(bucket) / media.name
        if not sidecar_path(media).exists():
            continue

        def change(d):
            d.update(extra)
            if tags:
                sidecar.apply_edits(d, add=tags)
        try:
            sidecar.update(media, change)
            marked += 1
        except Exception as e:
            warning(f"Couldn't mark {media.name}: {e}")
    if marked and tags:
        log_schedule(f"Tagged {marked} picture(s): {', '.join(tags)}", publish_destination, now, output)


def _fetch_image(url):
    """{name, image: base64 JPEG} for a picture at a public web address, or None (with a warning) when it can't be had."""
    from urllib.parse import urlparse
    host = urlparse(url).hostname or "?"
    try:
        import base64
        from io import BytesIO
        from PIL import Image
        from routes.api_v1 import inputs
        image = Image.open(BytesIO(inputs.fetch(url)))
        image.load()
        if image.mode != "RGB":
            image = image.convert("RGB")
        buf = BytesIO()
        image.save(buf, format="JPEG", quality=95)
        return {"name": f"{host}-{uuid.uuid4().hex[:8]}.jpg", "image": base64.b64encode(buf.getvalue()).decode("ascii")}
    except Exception as e:
        code = getattr(e, "code", e.__class__.__name__)
        warning(f"A generate instruction's picture from {host} was left out: {code}")
        return None


CHECK_SYSTEM = (
    "You check a picture made for a screen before it is shown. Read every word lettered in the picture, exactly as it "
    "is spelt there. Then judge it against the brief. Pass only if the brief is fully met.")
CHECK_SCHEMA = {"type": "object", "properties": {
    "ok": {"type": "boolean", "description": "true only if the picture meets every rule of the brief"},
    "read": {"type": "string", "description": "every word lettered in the picture, as spelt there"},
    "reason": {"type": "string", "description": "one short line: what fails, or 'fine'"}},
    "required": ["ok", "read", "reason"]}


def _check_picture(path, brief):
    """(ok, read, reason) from a vision model's look at the picture against the brief; ok None when it couldn't look."""
    import routes.openai
    try:
        got = routes.openai.openai_prompt(user_prompt=brief, system_prompt=CHECK_SYSTEM, schema=CHECK_SCHEMA,
                                          images=[str(path)]) or {}
        return bool(got.get("ok")), str(got.get("read") or ""), str(got.get("reason") or "")
    except Exception as e:
        return None, "", f"{type(e).__name__}"


def _generate_checked(instruction, check, context, now, output, publish_destination):
    """generate with `check` (owner, 1-2 Dec: a misspelt card; "a better 'check this is ok' pass"): each picture is
    read by a vision model against `check.brief` (e.g. "the only words are exactly 'Team bowling tonight' ..."), and
    redrawn up to `check.tries` times. Only the picture that passes gets the step's tags and metadata, with `checked`
    and `retried` recorded. If none passes and `check.letter` is given, the picture is drawn with no words at all and
    that line is lettered on it in plain type (`fallback: overlay`), so the words are always right."""
    from routes.bucketer import bucket_path
    brief = str(check.get("brief") or "").strip()
    tries = max(1, min(int(check.get("tries") or 3), 5))
    tags, meta = instruction.get("tags"), instruction.get("metadata")
    base = {k: v for k, v in instruction.items() if k not in ("check", "tags", "metadata", "output_var", "unless_tagged")}
    base.update(_checking=True, publish=False, output_var="_checked_paths")

    def draw(ins):
        context.setdefault("vars", {})["_checked_paths"] = []
        handle_generate(ins, context, now, output, publish_destination)
        got = context["vars"].get("_checked_paths") or []
        return got if isinstance(got, str) else (got[0] if isinstance(got, list) and got else None)

    for k in range(tries):
        path = draw(dict(base))
        if not path:
            continue
        ok, read, why = _check_picture(path, brief) if brief else (True, "", "")
        log_schedule(f"Check {k + 1}/{tries}: {'ok' if ok else 'fail' if ok is False else 'not checked'}"
                     + (f" (reads '{read}'; {why})" if read or why else ""), publish_destination, now, output)
        if ok is not False:
            _mark_generated([path], publish_destination, tags,
                            {**(meta or {}), "checked": "ok" if ok else "not checked", "retried": k},
                            publish_destination, now, output)
            if instruction.get("output_var"):
                context["vars"][instruction["output_var"]] = [path]
            return
    letter = str(check.get("letter") or "").strip()
    if not letter:
        log_schedule("Check: no picture passed; none kept", publish_destination, now, output)
        return
    plain = dict(base)
    plain["input"] = {**(base.get("input") or {}), "prompt": str((base.get("input") or {}).get("prompt") or "")
                      + " The picture has no words, letters, numbers or signs anywhere in it."}
    path = draw(plain)
    if not path:
        log_schedule("Check: the plain picture couldn't be made", publish_destination, now, output)
        return
    from PIL import Image
    image = Image.open(path).convert("RGB")
    _letter(image, letter[:80]).save(path, "JPEG", quality=92)
    _mark_generated([path], publish_destination, tags, {**(meta or {}), "checked": "fallback", "retried": tries,
                                                        "fallback": "overlay"}, publish_destination, now, output)
    log_schedule(f"Check: none of {tries} passed; drew it without words and lettered '{letter[:80]}' on it",
                 publish_destination, now, output)
    if instruction.get("output_var"):
        context["vars"][instruction["output_var"]] = [path]


def handle_generate(instruction, context, now, output, publish_destination):
    """Handle the generate instruction."""
    return _handle_generate(instruction, context, now, output, publish_destination)


def _handle_generate(instruction, context, now, output, publish_destination):
    """Handle the generate instruction."""
    if _generation_refused("generate", publish_destination, now, output):
        return
    # unless_tagged: draw only when no picture in this screen's bucket carries that tag yet (owner, 1 Dec: approving a
    # post again shows its picture again, it doesn't draw a new one). An empty one draws as usual.
    if instruction.get("unless_tagged") and _already_tagged(publish_destination, instruction["unless_tagged"]):
        log_schedule(f"Not drawn: a picture tagged {instruction['unless_tagged']} is already here",
                     publish_destination, now, output)
        return
    if isinstance(instruction.get("check"), dict) and not instruction.get("_checking"):
        return _generate_checked(instruction, instruction["check"], context, now, output, publish_destination)
    # The instruction has already been processed with Jinja templating
    prompt = ""
    # Extract the prompt from instruction
    if "input" in instruction:
        if isinstance(instruction["input"], dict):
            if "prompt" in instruction["input"]:
                prompt = instruction["input"]["prompt"]
    
    # Get fields - no need to process Jinja again since it was done at instruction level
    refiner = instruction.get("refiner")
    workflow = instruction.get("workflow")
    
    # Process images parameter if provided
    images = instruction.get("images", [])
    
    # If no prompt found and no images provided, log an error
    # For image-to-image generation (like upscaling), a prompt is not required
    if not prompt and not images:
        error_msg = "No prompt provided for generate instruction."
        log_schedule(error_msg, publish_destination, now, output)
        return
    if images:
        # Convert images to the expected format for the generation service
        # Each image should be a dict with both "name" and "image" keys
        formatted_images = []
        for img in images:
            if isinstance(img, str) and not img.strip():
                continue                      # a template that had no picture to give (e.g. an event with no photo)
            if isinstance(img, str) and img.strip().lower().startswith(("http://", "https://")):
                # a public web address (e.g. a photo link in an event's payload), fetched now, as the generation API
                # fetches one: public internet only, size-capped. One that fails is left out and the picture is still
                # made. Only its host is logged: the link itself may be private to whoever sent it.
                fetched = _fetch_image(img.strip())
                if fetched:
                    formatted_images.append(fetched)
                continue
            if isinstance(img, str):
                # If it's a string path, load and encode the image
                try:
                    from PIL import Image
                    import base64
                    from io import BytesIO
                    
                    # Load the image file
                    image_path = img
                    if not os.path.isabs(image_path):
                        # If relative path, make it absolute
                        image_path = os.path.abspath(image_path)
                    
                    if os.path.exists(image_path):
                        image = Image.open(image_path)
                        # Convert to RGB if needed for JPEG compatibility
                        if image.mode in ("RGBA", "P", "LA"):
                            image = image.convert("RGB")
                        
                        # Encode as base64 JPEG
                        buf = BytesIO()
                        image.save(buf, format="JPEG", quality=95)
                        base64_str = base64.b64encode(buf.getvalue()).decode("ascii")
                        
                        # Create the properly formatted object
                        formatted_images.append({
                            "name": os.path.basename(image_path),
                            "image": base64_str
                        })
                    else:
                        warning(f"Image file not found: {image_path}")
                except Exception as e:
                    warning(f"Failed to load image {img}: {e}")
            elif isinstance(img, dict) and "name" in img and "image" in img:
                # If it's already in the correct format, use it as is
                formatted_images.append(img)
            else:
                # Skip invalid formats
                warning(f"Invalid image format in scheduler instruction: {img}")
        images = formatted_images
    
    # Get new publish parameter (default True for backward compatibility)
    publish = instruction.get("publish", True)
    silent = instruction.get("silent", False)
    output_var = instruction.get("output_var")
    
    # ------------------------------------------------------------------
    # Determine requested batch size (if any) so we can log it clearly
    # ------------------------------------------------------------------
    requested_batch = None
    # Check additionalProperties string/dict – we already processed it into send_obj["data"] below, so we
    # will simply look it up afterwards.

    # Log and generate – mention batch size if >1
    log_msg = f"Generating from: '{prompt}'"
    requested_batch = instruction.get("additionalProperties", "")
    # If provided as key=value string (e.g. "batch=4") or JSON
    try:
        _ap = instruction.get("additionalProperties")
        batch_val = None
        if isinstance(_ap, str):
            # Look for batch in key=value pairs
            for prop in _ap.split(","):
                if "=" in prop:
                    k, v = prop.split("=", 1)
                    if k.strip() == "batch":
                        batch_val = int(v.strip())
                        break
        elif isinstance(_ap, dict):
            if "batch" in _ap:
                batch_val = int(_ap["batch"])
        if batch_val and batch_val > 1:
            log_msg += f" (batch of {batch_val})"
    except Exception:
        pass
    
    if refiner:
        log_msg += f" (using refiner: {refiner})"
    if workflow:
        log_msg += f" (using workflow: {workflow})"
    if not publish:
        log_msg += " (not publishing to display)"
    if silent:
        log_msg += " (silent mode)"
    
    log_schedule(log_msg, publish_destination, now, output)
    
    try:
        if (not prompt or prompt.strip() == "") and not images:
            error_msg = "No prompt supplied for generation."
            log_schedule(error_msg, publish_destination, now, output)
            return 
        
        debug(f"Preparing generation with prompt: '{prompt}', refiner: {refiner}, publish: {publish}")

        # Build the send object
        # If publish is False, we send empty targets list to prevent display
        targets = [publish_destination] if publish else []
        
        # Load target config to get maxwidth/maxheight for downscaler (same as frontend)
        target_config = {}
        if publish_destination:
            try:
                from routes.utils import findfile
                from routes.generate import loosely_matches
                import json
                filepath = findfile("publish-destinations.json")
                if filepath:
                    with open(filepath, "r") as file:
                        publish_destinations = json.load(file)
                    
                    # Find the target config (same matching logic as frontend)
                    target_config = next(
                        (item for item in publish_destinations if
                         loosely_matches(item.get("id", ""), publish_destination) or
                         loosely_matches(item.get("name", ""), publish_destination)),
                        {}
                    )
            except Exception as e:
                debug(f"Failed to load target config: {e}")
        
        # Create base send object with required fields
        send_obj = {
            "data": {
                "prompt": prompt,
                "images": images,  # Use processed images from instruction
                "refiner": refiner,
                "workflow": workflow,
                "targets": targets,
                "silent": silent,
                # Add target dimensions for downscaler (same as frontend)
                "maxwidth": target_config.get("maxwidth"),
                "maxheight": target_config.get("maxheight")
            }
        }
        # a video from the picture on the screen to the new one, played once as it changes (routes/transitions.py)
        if instruction.get("transition") and publish:
            send_obj["data"]["transition"] = True
        # avoid_recent: the last N pictures of its history_var (their refined prompts) go to the refiner as `recent`,
        # to stay away from, beside the prompt rather than in it (owner, 1 Dec: the-beast had its history pasted into
        # the prompt, which was then kept and shown with each picture)
        n_recent = instruction.get("avoid_recent")
        hv = instruction.get("history_var")
        if n_recent and hv:
            try:
                past = (context.get("vars", {}).get(hv) or [])[-int(n_recent):]
                send_obj["data"]["recent"] = [e.get("refined_prompt") for e in past
                                              if isinstance(e, dict) and e.get("refined_prompt")]
            except (TypeError, ValueError):
                pass

        # Handle additionalProperties - can be string containing JSON or key=value format
        if "additionalProperties" in instruction:
            props = instruction["additionalProperties"]
            if isinstance(props, str):
                # Try to parse as JSON first
                try:
                    props_dict = json.loads(props)
                    if isinstance(props_dict, dict):
                        # Successfully parsed JSON object
                        for key, value in props_dict.items():
                            send_obj["data"][key] = value
                    else:
                        # JSON parsed but not an object - treat as key=value string
                        raise ValueError("Not a JSON object")
                except (json.JSONDecodeError, ValueError):
                    # Not valid JSON, treat as key=value string
                    if props:
                        for prop in props.split(","):
                            if "=" in prop:
                                key, value = prop.split("=", 1)
                                key = key.strip()
                                value = value.strip()
                                # Try to convert to number if possible
                                try:
                                    if "." in value:
                                        value = float(value)
                                    else:
                                        value = int(value)
                                except ValueError:
                                    pass  # Keep as string if not a number
                                send_obj["data"][key] = value
            elif isinstance(props, dict):
                # Direct object format - add all properties
                for key, value in props.items():
                    send_obj["data"][key] = value

        # Now let's generate with prompt 
        # Include batch info (if previously detected)
        start_msg = f"Starting image generation with prompt: '{prompt}', refiner: {refiner}"
        try:
            if batch_val and batch_val > 1:
                start_msg += f", batch={batch_val}"
        except Exception:
            pass
        
        log_schedule(start_msg, publish_destination, now, output)
            
        # Get the generation service from our factory
        generation_service = get_generation_service()
        
        # Log request summary without base64 image data
        request_summary = {
            "prompt": send_obj.get("data", {}).get("prompt", ""),
            "workflow": send_obj.get("data", {}).get("workflow", ""),
            "refiner": send_obj.get("data", {}).get("refiner", ""),
            "image_count": len(send_obj.get("data", {}).get("images", []))
        }
        debug(f"Sending generation request: {json.dumps(request_summary)}")
        
        # Call the service
        if hasattr(generation_service, 'handle_image_generation'):
            # It's a mock service object - used in tests
            response = generation_service.handle_image_generation(
                input_obj=send_obj,
                wait=True,
                source="scheduler"
            )
        else:
            # It's a function - used in production
            response = generation_service(
                input_obj=send_obj,
                wait=True,
                source="scheduler"
            )

        debug(f"Response from image generation: '{response}'")
        
        # Extract the image paths from the response
        image_paths = []
        
        if not response:
            error_msg = "Image generation returned no results."
            log_schedule(error_msg, publish_destination, now, output)
            # Continue with empty image_paths instead of returning early
        elif isinstance(response, list):
            for result in response:
                if isinstance(result, dict):
                    # Get the image path - prefer published_path, fallback to message
                    path = result.get("published_path") or result.get("message")
                    if path:
                        image_paths.append(path)
        
        # If publish is False, we need to manually save to bucket using publish_to_destination: this scheduler's,
        # or the one named in save_to (e.g. the cloud filing a day's picture with the screen that shows it first)
        save_to = (instruction.get("save_to") or "").strip() or publish_destination
        if not publish and image_paths:
            saved_paths = []
            
            # Generate a batch_id for this batch of images
            batch_id = f"batch_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
            
            # Prepare metadata for the batch images
            # what the refiner made of the prompt, so the picture's info shows what was drawn (owner, 1 Dec)
            done = next((r for r in response or [] if isinstance(r, dict) and r.get("actual_final_prompt")), {})
            batch_metadata = {
                "prompt": prompt,
                **({"refined_prompt": done["actual_refined_prompt"]} if done.get("actual_refined_prompt") else {}),
                **({"final_prompt": done["actual_final_prompt"]} if done.get("actual_final_prompt") else {}),
                "workflow": workflow,
                "refiner": refiner,
                "batch_id": batch_id,
                "when_generated": now.isoformat(),
                "publish": False  # Mark that this was not published to display
            }
            
            # Add any additional metadata from the instruction
            if "metadata" in instruction:
                batch_metadata.update(instruction["metadata"])
            
            for idx, path in enumerate(image_paths):
                # Add batch index to metadata
                image_metadata = batch_metadata.copy()
                image_metadata["batch_index"] = idx
                # how it was made, as the generator page keeps it (owner, 1 Dec: Workflow, Seed, Took, Cost were blank)
                made = response[idx] if isinstance(response, list) and idx < len(response) and isinstance(response[idx], dict) else done
                for key, src in (("workflow", "actual_workflow_id"), ("seed", "seed"),
                                 ("generation_time_seconds", "generation_time_seconds"),
                                 ("generation_cost_gbp", "generation_cost_gbp")):
                    if made.get(src) not in (None, ""):
                        image_metadata[key] = made[src]
                
                # Call publish_to_destination with silent=True to save to bucket without display
                pub_result = publish_to_destination(
                    source=path,
                    publish_destination_id=save_to,
                    silent=True,  # This prevents overlays but still saves to bucket
                    metadata=image_metadata,
                    batch_id=batch_id,
                    update_published=False  # Don't update the published pointer for batch images
                )
                
                if pub_result.get("success"):
                    # Get the actual bucket path from the result
                    if "meta" in pub_result and "filename" in pub_result["meta"]:
                        # Store the full bucket path, not just the filename
                        from routes.bucketer import bucket_path
                        full_path = str(bucket_path(save_to) / pub_result["meta"]["filename"])
                        saved_paths.append(full_path)
                    else:
                        saved_paths.append(path)
                else:
                    warning(f"Failed to save {path} to bucket: {pub_result.get('error', 'Unknown error')}")
            
            if saved_paths:
                image_paths = saved_paths
                debug(f"Saved {len(saved_paths)} images to bucket (silent mode).")
        
        # tags: the schedule's own words on each picture made (a selecting command's `tag` finds them); metadata
        # reaches the sidecar here too when the generation published the picture itself (the branch above gave it
        # to the silent save). E.g. a showing window: {"show_from": ..., "show_until": ...} (routes/bucket_select.py)
        _mark_generated(image_paths, save_to, instruction.get("tags"),
                        instruction.get("metadata") if publish else None, publish_destination, now, output)

        # Store in output variable(s) if specified
        if output_var and image_paths:
            # Single output_var - store single path or list
            if len(image_paths) == 1:
                context["vars"][output_var] = image_paths[0]
                debug(f"Stored image path in variable '{output_var}': {image_paths[0]}")
            else:
                context["vars"][output_var] = image_paths
                debug(f"Stored {len(image_paths)} image paths in variable '{output_var}'")
        
        # Keep backward compatibility - store first image in context["last_generated"]
        if image_paths:
            context["last_generated"] = image_paths[0]
            debug(f"Stored first image path in context['last_generated']: {image_paths[0]}")

        # Handle history if specified
        history_var = instruction.get("history_var")
        if history_var:
            if history_var not in context["vars"]:
                context["vars"][history_var] = []
            
            # Truncate prompt for history to prevent large entries
            stored_prompt = prompt
            if len(stored_prompt) > 50:
                stored_prompt = stored_prompt[:47] + "..."
                
            # Append entry to history with standardized fields; with the refiner's prompt, so a schedule can feed
            # the recent pictures back in (e.g. "unlike these")
            refined = next((r.get("actual_refined_prompt") for r in response or [] if isinstance(r, dict)
                            and r.get("actual_refined_prompt")), None)
            context["vars"][history_var].append({
                "timestamp": now.strftime("%Y-%m-%d %H:%M:%S"),
                "type": "generation",
                "prompt": stored_prompt,
                "refiner": refiner,
                "workflow": workflow,
                "image_paths": image_paths,
                "published": publish,
                **({"refined_prompt": str(refined)[:400]} if refined else {}),
            })
            
            # Cap history size to prevent unlimited growth (history_size: this history's own cap)
            cap = int(instruction.get("history_size") or MAX_HISTORY_SIZE)
            if len(context["vars"][history_var]) > cap:
                # Remove oldest entries first (keeping the most recent entries)
                context["vars"][history_var] = context["vars"][history_var][-cap:]
                debug(f"Capped {history_var} at {cap} entries")
        
        success_msg = f"Generated {len(image_paths)} image(s) from: '{prompt}'"
        if not publish:
            success_msg += " (saved to bucket only, not displayed)"
                
        # Log each generated image individually for better visibility
        if image_paths:
            for i, pth in enumerate(image_paths, start=1):
                log_schedule(f" → Image {i}/{len(image_paths)}: {os.path.basename(pth)}", publish_destination, now, output)
        else:
            log_schedule(" → No images were generated", publish_destination, now, output)
        
        log_schedule(f"GENERATE SUCCESS: {success_msg}", publish_destination, now, output)
        
    except Exception as e:
        error_msg = f"Error in handle_generate: {str(e)}"
        log_schedule(error_msg, publish_destination, now, output)
        import traceback
        error(traceback.format_exc())

def _animate_ahead(image, to, prompt, pace, publish_destination, now, output):
    """animate with an `image` (a picture in a bucket): with `to`, the transition from it to that picture, made now
    and kept with both (routes/transitions.commission: a publish from one to the other plays it); without, its clip,
    if the screens' triage says something in it should move (else none), made in the background and filed with it."""
    from pathlib import Path
    if not image or not Path(image).exists() or (to is not None and (not to or not Path(to).exists())):
        log_schedule(f"animate: nothing to do ({image!r} to {to!r})", publish_destination, now, output)
        return None
    if to is not None:
        from routes.transitions import commission_later
        if Path(image).resolve() == Path(to).resolve():
            return None

        # in the background, two at a time, and made again after a restart (routes/transitions.commission_later): made
        # in line, each held the schedule's loop for minutes (25 Nov 03:19-04:01: the cloud's loop didn't tick for over
        # 10 min, "scheduler wedged" alerts); a publish that comes before it is made cross-fades
        commission_later(image, to)
        log_schedule(f"ANIMATE: the transition {os.path.basename(image)} -> {os.path.basename(to)}, made in the background",
                     publish_destination, now, output)
        return None
    import threading
    from routes.generate_handler import animate_still, triage_motion
    path = Path(image)

    def run():
        brief, chosen, loops = (prompt, pace, None) if prompt else triage_motion(str(path))
        if not brief:
            info(f"[animate] {path.name}: the triage says still, so no clip")
            return
        animate_still(path.parent.name, path.name, brief, pace or chosen, source="scheduler", continuous=loops)
    threading.Thread(target=run, name=f"animate-ahead-{path.name[:16]}", daemon=True).start()
    log_schedule(f"ANIMATE: a clip of {path.name}, if it should move", publish_destination, now, output)
    return None


def handle_animate(instruction, context, now, output, publish_destination):
    if _generation_refused("animate", publish_destination, now, output):
        return
    if instruction.get("image"):
        return _animate_ahead(instruction.get("image"), instruction.get("to"), instruction.get("prompt") or "",
                              (instruction.get("pace") or "").strip().lower() or None, publish_destination, now, output)
    # Extract the prompt - no need to process with Jinja again
    prompt = instruction.get("prompt") or ""   # the schema's field (an old schedule may carry input.prompt)

    if "input" in instruction:
        if isinstance(instruction["input"], dict):
            if "prompt" in instruction["input"]:
                prompt = instruction["input"]["prompt"]

    # Make the request to the animate endpoint
    try:
        # Get the animation service from our factory
        animation_service = get_animation_service()
        
        # Get the source image path
        image_path = context.get("last_generated", "unknown file")
        success_msg = f"Started animation of {image_path}"
        
        # Get refiner - no need to process with Jinja again
        refiner = instruction.get("refiner", "animator")
        
        # Create an obj dictionary similar to what alexa.process provides
        obj = {
            "data": {
                "targets": [publish_destination],
                "refiner": refiner,
                "prompt": prompt if prompt else None,
                "image_path": image_path,
                "pace": (instruction.get("pace") or "").strip().lower() or None,
            }
        }
        
        # Call with appropriate method depending on what we got
        if hasattr(animation_service, 'animate'):
            # It's a mock service object - used in tests
            result = animation_service.animate(
                targets=[publish_destination], 
                obj=obj,
                source="scheduler"
            )
        else:
            # It's a function - used in production
            result = animation_service(
                targets=[publish_destination], 
                obj=obj,
                source="scheduler"
            )
        
        # Handle history tracking if specified
        history_var = instruction.get("history_var")
        if history_var:
            if history_var not in context["vars"]:
                context["vars"][history_var] = []
            
            # Truncate prompt for history to prevent large entries
            stored_prompt = prompt
            if len(stored_prompt) > 50:
                stored_prompt = stored_prompt[:47] + "..."
                
            # Add animation details to history with standardized fields
            animation_id = result.get("animation_id", "unknown") if isinstance(result, dict) else "unknown"
            context["vars"][history_var].append({
                "timestamp": now.strftime("%Y-%m-%d %H:%M:%S"),
                "type": "animation",
                "prompt": stored_prompt,
                "image_path": image_path,
                "refiner": refiner,
                "animation_id": animation_id
            })
            
            # Cap history size to prevent unlimited growth
            if len(context["vars"][history_var]) > MAX_HISTORY_SIZE:
                # Remove oldest entries first (keeping most recent MAX_HISTORY_SIZE entries)
                context["vars"][history_var] = context["vars"][history_var][-MAX_HISTORY_SIZE:]
                debug(f"Capped {history_var} at {MAX_HISTORY_SIZE} entries")
        
        log_schedule(f"ANIMATE SUCCESS: {success_msg}", publish_destination, now, output)
        return result
    except Exception as e:
        error_msg = f"Error in handle_animate: {str(e)}"
        log_schedule(error_msg, publish_destination, now, output)
        import traceback
        error(traceback.format_exc())
        return None

def handle_display(instruction, context, now, output, publish_destination):
    show = instruction["show"]
    if show not in ["Next", "Random", "Previous", "Fair", "Blank"]:
        error_msg = f"Invalid display mode: {show}. Must be 'Next', 'Random', 'Previous', 'Fair', or 'Blank'."
        log_schedule(error_msg, publish_destination, now, output)
        return False

    # Use the display service from the factory
    display_service = get_display_service()
    
    # bucket: another bucket's favourites (the Library's), else this screen's own
    bucket = instruction.get("bucket")      # one bucket, or several (a list, or names with commas)
    bucket = [str(b).strip() for b in bucket if str(b).strip()] or None if isinstance(bucket, list) \
        else (str(bucket or "").strip() or None)
    # tag: only the pictures carrying it, favourites or not (routes/bucket_select.py)
    tag = str(instruction.get("tag") or "").strip() or None
    # A tag that is there but comes out empty (a template that found nothing) shows nothing, as purge's: without this
    # it would fall back to the favourites (owner, 1 Dec: "show now" is a display scoped to a card's id, when asked)
    if "tag" in instruction and not tag:
        log_schedule("Display skipped: its tag is empty", publish_destination, now, output)
        return False
    # day: only the pictures made that day ("today", "yesterday", a date; routes/bucket_select.py), so a screen's
    # Next / Previous walk its day with no list (owner, 1 Dec)
    day = str(instruction.get("day") or "").strip() or None
    # also_tag: the pictures carrying it join in whatever their day (owner, 3 Dec: the cards in their windows step
    # with the day's set on the-beast's next / previous)
    also_tag = str(instruction.get("also_tag") or "").strip() or None
    # also_every: with also_tag, next / previous keep the clock's rhythm, one of those after every N (owner, 3 Dec)
    also_every = str(instruction.get("also_every") or "").strip() or None
    transition = str(instruction.get("transition", "")).strip().lower() in ("true", "1", "yes")
    result = display_service(
        publish_destination_id=publish_destination,
        mode=show,
        silent=instruction.get("silent", False),
        **({"bucket": bucket} if bucket else {}),
        **({"tag": tag} if tag else {}),
        **({"day": day} if day else {}),
        **({"also_tag": also_tag} if also_tag else {}),
        **({"also_every": also_every} if also_tag and also_every else {}),
        **({"transition": True} if transition else {}),
    )

    if not result.get("success"):
        error_msg = f"Failed to display {show.lower()} image: {result.get('error')}"
        log_schedule(error_msg, publish_destination, now, output)
        return False

    show_type = show.lower()
    what = (f"picture tagged {tag}" if tag else "picture" if day else "favorite") + (f" from {day}" if day else "") \
        + (f" from {bucket}" if bucket else "")
    message = f"Nothing to display: no {what} to show now" if result.get("nothing") else f"Displayed {show_type} {what}"
    log_schedule(message, publish_destination, now, output)
    return False

def handle_sleep(instruction, context, now, output, publish_destination):
    duration = instruction["duration"]
    msg = f"Sleeping display for {duration} minutes."
    log_schedule(msg, publish_destination, now, output)
    return False

def handle_wait(instruction, context, now, output, publish_destination):
    """
    Process a wait instruction. This pauses execution for the specified duration,
    but allows urgent events to interrupt the wait.
    
    The wait is implemented as a non-blocking state rather than an actual delay,
    so the scheduler continues running and can process urgent events.
    
    Args:
        instruction: The wait instruction with a 'duration' property (can be string with units or number)
        context: The current context
        now: Current datetime
        output: List to append log messages to
        publish_destination: The current scheduler's publish destination ID
        
    Returns:
        bool: True if wait is complete, False if still waiting
    """
    from routes.scheduler_utils import parse_duration
    
    # Store the last time the wait status was checked, to avoid excessive logging
    # This is a static variable that persists between function calls
    if not hasattr(handle_wait, '_last_check_times'):
        handle_wait._last_check_times = {}
    
    # Get a unique key for this wait instance
    wait_instance_key = f"{publish_destination}"
    
    # Only perform detailed processing and logging at most once every 2 seconds for each destination
    current_time = time()
    last_check_time = handle_wait._last_check_times.get(wait_instance_key, 0)
    should_process_fully = (current_time - last_check_time) >= 2.0
    
    # Get duration - already processed by process_instruction_jinja
    duration_raw = instruction.get("duration")
    
    # Don't log anything for duration 0 - this is just a status check call
    is_status_check = duration_raw == 0 or duration_raw == "0"
    
    # Parse the duration into seconds using the utility function
    try:
        seconds = parse_duration(duration_raw, default_seconds=60)
        if should_process_fully and not is_status_check:
            debug_str = f"Parsed wait duration '{duration_raw}' to {seconds} seconds"
            log_schedule(debug_str, publish_destination, now, output)
            handle_wait._last_check_times[wait_instance_key] = current_time
    except (ValueError, TypeError) as e:
        if should_process_fully and not is_status_check:
            error_msg = f"Invalid wait duration: '{duration_raw}' - using default of 1 minute"
            log_schedule(error_msg, publish_destination, now, output)
            handle_wait._last_check_times[wait_instance_key] = current_time
        seconds = 60  # Default to 1 minute
    
    # Convert back to minutes for display
    duration_minutes = seconds / 60
    
    # Handle any errors in the wait state
    try:    
        # If we're not already waiting, start the wait
        if "wait_until" not in context:
            # Calculate end time
            wait_until = now + timedelta(seconds=seconds)
            context["wait_until"] = wait_until  # Store as datetime object
            context["last_wait_log"] = now  # Initialize last log time
            
            # Format duration for display
            if duration_minutes < 1:
                seconds_display = int(seconds)
                duration_str = f"{seconds_display} second{'s' if seconds_display != 1 else ''}"
            elif duration_minutes == int(duration_minutes):
                minutes_display = int(duration_minutes)
                duration_str = f"{minutes_display} minute{'s' if minutes_display != 1 else ''}"
            else:
                minutes_display = int(duration_minutes)
                seconds_display = int((duration_minutes - minutes_display) * 60)
                duration_str = f"{minutes_display} minute{'s' if minutes_display != 1 else ''}"
                if seconds_display > 0:
                    duration_str += f" and {seconds_display} second{'s' if seconds_display != 1 else ''}"
                
            msg = f"Started waiting for {duration_str} (until {wait_until.strftime('%H:%M:%S')})"
            log_schedule(msg, publish_destination, now, output)
            handle_wait._last_check_times[wait_instance_key] = current_time
            return False  # Don't unload yet - we're just starting the wait
        
        # Ensure wait_until is a datetime object
        wait_until = context["wait_until"]
        if isinstance(wait_until, str):
            # If it's a string (from JSON serialization), convert it back to datetime
            try:
                from dateutil import parser
                wait_until = parser.parse(wait_until)
                context["wait_until"] = wait_until  # Update with the proper datetime object
            except Exception as e:
                if should_process_fully:
                    error_msg = f"Error in wait: could not parse wait_until date: {e}"
                    log_schedule(error_msg, publish_destination, now, output)
                    handle_wait._last_check_times[wait_instance_key] = current_time
                # Reset the wait state to avoid getting stuck
                if "wait_until" in context:
                    del context["wait_until"]
                if "last_wait_log" in context:
                    del context["last_wait_log"]
                return True  # Signal that we can unload now
        
        # If we are waiting, check if it's complete
        if now >= wait_until:
            msg = "Wait period complete"
            log_schedule(msg, publish_destination, now, output)
            del context["wait_until"]  # Clear the wait state
            if "last_wait_log" in context:
                del context["last_wait_log"]  # Also clear the log timestamp
            handle_wait._last_check_times[wait_instance_key] = current_time
            return True  # Signal that we can unload now
        
        # Only log status update every 60 seconds (instead of 30)
        last_log = context.get("last_wait_log", now - timedelta(seconds=61))
        # Ensure last_log is a datetime object
        if isinstance(last_log, str):
            try:
                from dateutil import parser
                last_log = parser.parse(last_log)
            except Exception:
                last_log = now - timedelta(seconds=61)  # Default if parsing fails
        
        should_log = (now - last_log).total_seconds() >= 60
        
        if should_log and should_process_fully:
            # Still waiting
            remaining = (wait_until - now).total_seconds() / 60
            
            # Format remaining time for display
            if remaining < 1:
                seconds_remaining = int(remaining * 60)
                remaining_str = f"{seconds_remaining} second{'s' if seconds_remaining != 1 else ''}"
            elif remaining == int(remaining):
                minutes_remaining = int(remaining)
                remaining_str = f"{minutes_remaining} minute{'s' if minutes_remaining != 1 else ''}"
            else:
                minutes_remaining = int(remaining)
                seconds_remaining = int((remaining - minutes_remaining) * 60)
                remaining_str = f"{minutes_remaining} minute{'s' if minutes_remaining != 1 else ''}"
                if seconds_remaining > 0:
                    remaining_str += f" and {seconds_remaining} second{'s' if seconds_remaining != 1 else ''}"
            
            msg = f"Still waiting, {remaining_str} remaining"
            log_schedule(msg, publish_destination, now, output)
            context["last_wait_log"] = now  # Update the timestamp
            handle_wait._last_check_times[wait_instance_key] = current_time
    except Exception as e:
        if should_process_fully:
            error_msg = f"Error in wait: {str(e)}"
            log_schedule(error_msg, publish_destination, now, output)
            handle_wait._last_check_times[wait_instance_key] = current_time
        # Reset the wait state to avoid getting stuck
        if "wait_until" in context:
            del context["wait_until"]
        if "last_wait_log" in context:
            del context["last_wait_log"]
        return True  # Signal that we can unload now
    
    return False  # Don't unload while still waiting

def handle_unload(instruction, context, now, output, publish_destination):
    """
    Handle the unload instruction using proper stack management.
    This will pop the current schedule from the stack and restore the previous one.
    """
    from routes.scheduler_utils import unload_schedule_from_stack
    
    msg = "Processing unload instruction with proper stack management."
    log_schedule(msg, publish_destination, now, output)
    
    # Use the proper stack-based unload function
    result = unload_schedule_from_stack(publish_destination)
    
    if result["status"] == "success":
        if result.get("scheduler_stopped", False):
            success_msg = "Unloaded last schedule and stopped scheduler."
        else:
            success_msg = f"Unloaded schedule from stack. {result['stack_size']} schedule(s) remaining."
        log_schedule(success_msg, publish_destination, now, output)
        return True  # Signal successful unload
    else:
        error_msg = f"Failed to unload schedule: {result['message']}"
        log_schedule(error_msg, publish_destination, now, output)
        return False  # Signal failed unload

def handle_device_media_sync(instruction, context, now, output, publish_destination):
    """Handle device media sync instruction."""
    try:
        result = device_sync(publish_destination)
        if result == "fail":
            log_schedule("Device media sync failed", publish_destination, now, output)
        elif result == "no_action":
            log_schedule("Device media sync - no action needed", publish_destination, now, output)
        else:
            log_schedule("Device media sync started successfully", publish_destination, now, output)
    except Exception as e:
        error_msg = f"Error in handle_device_media_sync: {str(e)}"
        log_schedule(error_msg, publish_destination, now, output)
        import traceback
        error(traceback.format_exc())

def handle_device_wake(instruction, context, now, output, publish_destination):
    """Handle device wake instruction."""
    try:
        # Use a longer timeout for wake operations to allow for TV response
        result = device_wake(publish_destination, timeout=30)
        if result == "fail":
            log_schedule("Device wake failed", publish_destination, now, output)
        elif result == "no_action":
            log_schedule("Device wake - no action needed", publish_destination, now, output)
        else:
            log_schedule("Device wake completed successfully", publish_destination, now, output)
    except Exception as e:
        error_msg = f"Error in handle_device_wake: {str(e)}"
        log_schedule(error_msg, publish_destination, now, output)
        import traceback
        error(traceback.format_exc())

def handle_device_sleep(instruction, context, now, output, publish_destination):
    """Handle device sleep instruction."""
    try:
        result = device_sleep(publish_destination)
        if result == "fail":
            log_schedule("Device sleep failed", publish_destination, now, output)
        elif result == "no_action":
            log_schedule("Device sleep - no action needed", publish_destination, now, output)
        else:
            log_schedule("Device sleep completed successfully", publish_destination, now, output)
    except Exception as e:
        error_msg = f"Error in handle_device_sleep: {str(e)}"
        log_schedule(error_msg, publish_destination, now, output)
        import traceback
        error(traceback.format_exc())

def handle_device_standby(instruction, context, now, output, publish_destination):
    """Handle device standby instruction."""
    debug(f"*************************************************handle_device_standby: {publish_destination}")
    try:
        device_standby(publish_destination)
        log_schedule("Device standby completed", publish_destination, now, output)
    except Exception as e:
        error_msg = f"Error in handle_device_standby: {str(e)}"
        log_schedule(error_msg, publish_destination, now, output)
        import traceback
        error(traceback.format_exc())

def handle_for_each(instruction, context, now, output, publish_destination):
    """Run instructions_block once for each of `items` (a list, a var's name, or a Jinja expression such as
    "range(n)" or "day_set[2:5]"), with the item in `as` (default "item") and its place in `index_as` (default
    "index"). Each round's instructions go to the front of the queue, so a wait or a generate inside it behaves as
    anywhere else. The instruction arrives as written (run_instruction): its block is templated as it runs."""
    import copy
    from routes.scheduler_queue import get_instruction_queue
    from routes.scheduler_utils import jinja_value
    raw = instruction.get("items")
    vars_ = context.get("vars", {})
    items = vars_[raw] if isinstance(raw, str) and raw in vars_ else jinja_value(raw, context, publish_destination)
    if isinstance(items, (str, dict)) or items is None:
        items = [items] if items else []
    items = list(items)
    as_, index_as = instruction.get("as") or "item", instruction.get("index_as") or "index"
    block = instruction.get("instructions_block") or []
    expanded = []
    for i, item in enumerate(items):
        expanded += [{"action": "set_var", "var": as_, "value": item},
                     {"action": "set_var", "var": index_as, "value": i},
                     *copy.deepcopy(block)]
    # the rounds read their block's event, as its other steps do (run_instruction restores _event_ctx), even when
    # another event's block runs between them (25 Nov e2e: a round read the newer event)
    ev = (context.get("vars") or {}).get("_event")
    if isinstance(ev, dict):
        expanded = [dict(x, _event_ctx=ev) if isinstance(x, dict) else x for x in expanded]
    get_instruction_queue(publish_destination).push_front(expanded)
    log_schedule(f"For each of {len(items)} items: {len(block)} instructions each", publish_destination, now, output)
    return False


def handle_set_var(instruction, context, now, output, publish_destination):
    # Process Jinja templates in the instruction at execution time
    from routes.scheduler_utils import process_jinja_template
    processed_instruction = process_jinja_template(instruction, context, publish_destination)
    
    # Get var_name - now processed with Jinja at execution time
    var_name = processed_instruction.get("var")
    
    # Special case: if var_name is null, reset all variables in the context
    if var_name is None:
        # If context doesn't have vars dict yet, nothing to do
        if "vars" not in context:
            context["vars"] = {}
            
        # Store the old variable count for logging
        old_var_count = len(context["vars"])
        
        # Clear all variables
        context["vars"].clear()
        
        msg = f"Reset context: cleared {old_var_count} variables."
        log_schedule(msg, publish_destination, now, output)
        return False
    
    # Regular set_var behavior for named variables
    # Support both direct value and nested input.value format
    value = None
    if "value" in processed_instruction:
        value = processed_instruction["value"]
    elif "input" in processed_instruction and isinstance(processed_instruction["input"], dict):
        if "value" in processed_instruction["input"]:
            value = processed_instruction["input"]["value"]
        elif "var_ref" in processed_instruction["input"]:
            ref_var = processed_instruction["input"]["var_ref"]
            if "vars" in context and ref_var in context["vars"]:
                value = context["vars"][ref_var]
            elif "default" in processed_instruction:
                value = processed_instruction["default"]
        elif len(processed_instruction["input"]) == 0:
            # If input is an empty object {}, interpret as explicitly setting to null
            value = None
    
    # Fix: Check for top-level default if no value was found through other methods
    if value is None and "default" in processed_instruction:
        value = processed_instruction["default"]

    # One element of a list (a number) or a dict (a key), or a list cut to a length: the rest is kept
    index, length = processed_instruction.get("index"), processed_instruction.get("length")
    if index not in (None, "") or length not in (None, ""):
        cur = context["vars"].get(var_name)
        if index not in (None, ""):
            if isinstance(cur, dict) or not str(index).strip().isdigit():
                cur = dict(cur) if isinstance(cur, dict) else {}
                cur[str(index)] = value
            else:
                cur, i = list(cur) if isinstance(cur, list) else [], int(str(index).strip())
                cur.extend([None] * (i + 1 - len(cur)))
                cur[i] = value
        if length not in (None, "") and isinstance(cur, list):
            cur = cur[:int(length)]
        context["vars"][var_name] = cur
        log_schedule(f"Set {var_name}[{index if index not in (None, '') else ':' + str(length)}] to {value}.",
                     publish_destination, now, output)
        return False
    
    if value is None and not ("input" in processed_instruction and isinstance(processed_instruction["input"], dict) and len(processed_instruction["input"]) == 0):
        error_msg = f"Error in set_var: could not determine value"
        log_schedule(error_msg, publish_destination, now, output)
        return False
    
    # If value is explicitly null, remove the variable from context if it exists
    if value is None and var_name in context["vars"]:
        del context["vars"][var_name]
        msg = f"Removed variable {var_name}."
        log_schedule(msg, publish_destination, now, output)
    else:
        # Attempt to convert string values to appropriate types
        if isinstance(value, str):
            # Try to convert to number (int or float) if it looks like one
            try:
                # Check if it's an integer
                if value.isdigit() or (value.startswith('-') and value[1:].isdigit()):
                    value = int(value)
                # Check if it's a float
                elif '.' in value and value.replace('.', '').replace('-', '').isdigit():
                    float_val = float(value)
                    # Keep as int if it's a whole number
                    if float_val == int(float_val):
                        value = int(float_val)
                    else:
                        value = float_val
                # Check if it's a boolean
                elif value.lower() in ['true', 'false']:
                    value = value.lower() == 'true'
            except (ValueError, AttributeError):
                # If conversion fails, keep as string
                pass
        
        context["vars"][var_name] = value
        msg = f"Set {var_name} to {value}."
        log_schedule(msg, publish_destination, now, output)
    
    # If this variable was set to null and was exported, remove its export registry entries
    if value is None:
        from routes.scheduler_utils import remove_exported_var
        removed = remove_exported_var(var_name, publish_destination)
        if removed:
            remove_msg = f"Removed export registry entries for {var_name} as it was set to null"
            log_schedule(remove_msg, publish_destination, now, output)
    
    return False

def handle_terminate(instruction, context, now, output, publish_destination):
    """
    Process a terminate instruction, which can end script execution in various ways.
    
    Args:
        instruction: The terminate instruction containing:
            - mode: 'normal' (default) runs final_instructions before terminating
                   'immediate' terminates without final_instructions
                   'block' exits current instruction block only
            - test: Optional Jinja expression that must evaluate to true
        context: The current context
        now: Current datetime
        output: List to append log messages to
        publish_destination: The current scheduler's publish destination ID
    
    Returns:
        str or bool: "EXIT_BLOCK" to exit current block, True to unload schedule, False otherwise
    """
    from routes.scheduler import running_schedulers
    from routes.scheduler_utils import scheduler_states, update_scheduler_state
    from routes.scheduler_utils import process_jinja_template
    from routes.scheduler_utils import throw_event, scheduler_schedule_stacks
    
    def jinja_string_to_bool(value):
        """
        Convert a Jinja template result (often a string) to a boolean in a robust way.
        Rules:
        1. If value is already bool -> return it.
        2. If value is int/float -> return value != 0
        3. If value is a string:
           - Strip whitespace, lower-case for comparison.
           - Explicit **false** strings: '', 'false', 'no', 'n', '0', 'off', 'none', 'null'.
           - Explicit **true** strings: 'true', 'yes', 'y', '1', 'on', 't'.
           - If string is numeric (e.g. '23', '0.0') -> convert and evaluate != 0
           - Anything else (non-empty) is treated as True.
        """
        # Case 1: Already boolean
        if isinstance(value, bool):
            return value
        
        # Case 2: Numeric types
        if isinstance(value, (int, float)):
            return value != 0
        
        # Case 3: Everything else – treat as string
        if value is None:
            return False
        
        if not isinstance(value, str):
            # Fallback to truthiness of the object
            return bool(value)
        
        v = value.strip()
        if not v:
            return False
        
        v_lower = v.lower()
        
        false_strings = {'false', 'no', 'n', '0', 'off', 'none', 'null'}
        true_strings = {'true', 'yes', 'y', '1', 'on', 't'}
        
        if v_lower in false_strings:
            return False
        if v_lower in true_strings:
            return True
        
        # Try numeric conversion
        try:
            num = float(v)
            return num != 0
        except ValueError:
            pass
        
        # Default: any other non-empty string is True
        return True
    
    # Get the terminate mode - 'normal' (default), 'immediate', or 'block'
    terminate_mode = instruction.get("mode", "normal")
    
    # Check test condition if provided. A test that is there but renders empty (it read a variable that isn't set) is
    # false, not missing: taken as missing it terminated unconditionally (25 Nov e2e: every replay ended at its guard)
    test_expr = instruction.get("test")
    if "test" in instruction and test_expr is not None:
        test_result = bool(str(test_expr).strip()) and jinja_string_to_bool(test_expr)
            
        if not test_result:
            msg = f"Terminate instruction test condition evaluated to false: '{test_expr}'"
            log_schedule(msg, publish_destination, now, output)
            return False  # Don't terminate if test is false
    else:
        # DEBUG: Show when no test condition
        msg = f"DEBUG TERMINATE: NO test condition found in instruction"
        log_schedule(msg, publish_destination, now, output)
    
    # Get current schedule to check prevent_unload
    prevent_unload = False
    try:
        if publish_destination in scheduler_schedule_stacks and scheduler_schedule_stacks[publish_destination]:
            current_schedule = scheduler_schedule_stacks[publish_destination][-1]
            prevent_unload = current_schedule.get("prevent_unload", False)
    except Exception as e:
        error_msg = f"Error accessing current schedule: {str(e)}"
        log_schedule(error_msg, publish_destination, now, output)
    
    # Check if this is already from an event to prevent infinite loop
    from_event = instruction.get("from_event", False)
    
    # For terminating, we'll throw a special event that will be picked up urgently
    if terminate_mode == "normal":
        msg = "Terminate instruction received (normal mode) - will run final_instructions before terminating."
        log_schedule(msg, publish_destination, now, output)
        
        # If this is from an event, don't throw another event (prevents infinite loop)
        if from_event:
            debug(f"Not throwing __terminate__ event as this instruction is already from an event")
            
            # Execute final actions when terminating from an event
            try:
                from routes.scheduler_utils import extract_instructions
                from routes.scheduler import scheduler_schedule_stacks, scheduler_logs, run_instruction
                
                # Get the current schedule
                if publish_destination in scheduler_schedule_stacks and scheduler_schedule_stacks[publish_destination]:
                    current_schedule = scheduler_schedule_stacks[publish_destination][-1]
                    final_instructions = extract_instructions(current_schedule.get("final_actions", {}))
                    
                    if final_instructions:
                        msg = "Executing final actions from terminate event"
                        log_schedule(msg, publish_destination, now, output)
                        
                        for instr in final_instructions:
                            try:
                                run_instruction(instr, context, now, output, publish_destination)
                            except Exception as e:
                                error_msg = f"Error running final instruction: {str(e)}"
                                log_schedule(error_msg, publish_destination, now, output)
                    else:
                        debug("No final actions to execute")
                else:
                    debug("No current schedule found for final actions")
                    
            except Exception as e:
                error_msg = f"Error executing final actions: {str(e)}"
                log_schedule(error_msg, publish_destination, now, output)
            
            return False
            
        # Throw a __terminate__ event which will be picked up urgently
        try:
            throw_event(
                scope=publish_destination,
                key="__terminate__", 
                ttl="60s",
                payload={
                    "mode": "normal",
                    "prevent_unload": prevent_unload
                }
            )
        except Exception as e:
            error_msg = f"Error throwing terminate event: {str(e)}"
            log_schedule(error_msg, publish_destination, now, output)
        
        return False  # Don't unload directly from here
        
    elif terminate_mode == "immediate":
        msg = "Terminate instruction received (immediate mode) - terminating immediately without running final_instructions."
        log_schedule(msg, publish_destination, now, output)
        
        # If this is from an event, don't throw another event (prevents infinite loop)
        if from_event:
            debug(f"Not throwing __terminate_immediate__ event as this instruction is already from an event")
            # If immediate termination from an event, signal that we should unload
            if prevent_unload:
                debug(f"Script has prevent_unload=true, stopping scheduler loop instead")
                from routes.scheduler import stop_scheduler
                stop_scheduler(publish_destination)
                return False
            return True  # Signal that we should unload
        
        # Throw a __terminate_immediate__ event which will be picked up urgently
        try:
            throw_event(
                scope=publish_destination,
                key="__terminate_immediate__", 
                ttl="60s",
                payload={
                    "mode": "immediate",
                    "prevent_unload": prevent_unload
                }
            )
        except Exception as e:
            error_msg = f"Error throwing immediate terminate event: {str(e)}"
            log_schedule(error_msg, publish_destination, now, output)
            
        return False  # Don't unload directly from here
        
    elif terminate_mode == "block":
        msg = "Terminate instruction received (block mode) - exiting current instruction block."
        log_schedule(msg, publish_destination, now, output)
        
        # The return value ends this block (scheduler_step removes the rest of it; run_instruction carries it out of
        # a for_each). It used to throw an urgent __exit_block__ event too, which lived 60 s and ended whatever block
        # ran next: the-beast's minute step ends most minutes, so a Slack post's block was killed after drawing its
        # card, before showing it (1 Dec). Block-scoped means this block only.
        return "EXIT_BLOCK"
        
    else:
        error_msg = f"Invalid terminate mode: {terminate_mode}"
        log_schedule(error_msg, publish_destination, now, output)
        return False

def handle_import_var(instruction, context, now, output, publish_destination):
    """
    Import a variable from another scheduler's context.
    
    Args:
        instruction: The import_var instruction object containing var_name and one of:
          - dest_id: The specific destination to import from
          - group: The group to import from
          - scope: 'global' to import from global scope
        context: The current context to modify
        now: Current datetime
        output: List to append log messages to
        publish_destination: The current scheduler's publish destination ID
    
    Returns:
        bool: False (don't unload the schedule)
    """
    from routes.scheduler_utils import get_exported_variables_with_values, register_imported_var, load_vars_registry, remove_imported_var
    # Explicitly import scheduler_contexts_stacks again to be safe
    from routes.scheduler_utils import scheduler_contexts_stacks
    
    var_name = instruction["var_name"]
    # The var name to import as - use the same name if not specified
    imported_as = instruction.get("as", var_name)
    
    # If imported_as is null, it's a request to remove the import
    if imported_as is None:
        removed = remove_imported_var(var_name, publish_destination)
        if removed:
            msg = f"Removed import for variable '{var_name}'"
            log_schedule(msg, publish_destination, now, output)
        else:
            msg = f"No import entry found for variable '{var_name}' to remove"
            log_schedule(msg, publish_destination, now, output)
        return False
    
    # Determine the source: can be a specific destination, a group, or global
    source_dest_id = instruction.get("dest_id", None)
    source_group = instruction.get("group", None)
    source_scope = instruction.get("scope", None)
    
    # Initialize vars if it doesn't exist
    if "vars" not in context:
        context["vars"] = {}
    
    # Handle different source types
    if source_dest_id:
        # Import from specific destination - original behavior
        available_vars = get_exported_variables_with_values(source_dest_id)
        source_type = "destination"
        source_id = source_dest_id
    elif source_group:
        # Import from a group - get all variables in this group
        registry = load_vars_registry()
        available_vars = {}
        if source_group in registry.get("groups", {}):
            # For each variable in the group
            for var, var_info in registry["groups"][source_group].items():
                owner_id = var_info["owner"]
                # Get the actual value from the owner's context
                value = None
                if owner_id in scheduler_contexts_stacks and scheduler_contexts_stacks[owner_id]:
                    owner_context = scheduler_contexts_stacks[owner_id][-1]
                    if "vars" in owner_context and var in owner_context["vars"]:
                        value = owner_context["vars"][var]
                
                # Add to available vars with value - even if value is None
                available_vars[var] = {
                    **var_info,
                    "value": value
                }
        source_type = "group"
        source_id = source_group
    elif source_scope:
        # The source_scope parameter can be used directly - no need to check for specific values
        # Import from scope - get all variables from that scope
        registry = load_vars_registry()
        available_vars = {}
        
        if source_scope == "global":
            # Check global scope
            scope_vars = registry.get("global", {})
            source_type = "global scope"
        else:
            # Check group scope
            scope_vars = registry.get("groups", {}).get(source_scope, {})
            source_type = "group scope"
        
        # Get values for all variables in the scope
        for var, var_info in scope_vars.items():
            owner_id = var_info["owner"]
            # Get the actual value from the owner's context
            value = None
            if owner_id in scheduler_contexts_stacks and scheduler_contexts_stacks[owner_id]:
                owner_context = scheduler_contexts_stacks[owner_id][-1]
                if "vars" in owner_context and var in owner_context["vars"]:
                    value = owner_context["vars"][var]
            
            # Add to available vars with value - even if value is None
            available_vars[var] = {
                **var_info,
                "value": value
            }
        
        source_id = source_scope
    else:
        # No valid source specified
        msg = f"Failed to import variable '{var_name}': No valid source (dest_id, group, or scope) specified"
        log_schedule(msg, publish_destination, now, output)
        return False
    
    # Check if the variable exists in the available variables
    if var_name in available_vars:
        # CHANGED: Import the variable even if value is None
        value = available_vars[var_name]["value"]
        context["vars"][imported_as] = value
        
        # Get the owner for registration
        owner_id = available_vars[var_name]["owner"]
        
        # Register the import in the registry - use different source_dest_id based on how we're importing
        register_source = None
        
        if source_dest_id:
            # Direct import from a specific destination - use owner_id
            register_source = owner_id
        elif source_group:
            # Import from a group - use the group name with special prefix
            register_source = f"group:{source_group}"
        elif source_scope:
            # Import from a scope - use the scope name with special prefix
            register_source = f"scope:{source_scope}"
        else:
            # Fallback - shouldn't happen with earlier validation
            register_source = owner_id
        
        register_imported_var(
            var_name=var_name,
            imported_as=imported_as,
            source_dest_id=register_source,  # Use the appropriate source based on import type
            importing_dest_id=publish_destination,
            timestamp=now.isoformat()
        )
        
        # Log success
        if value is None:
            msg = f"Imported variable '{var_name}' from {source_type} '{source_id}' as '{imported_as}' with null value"
        else:
            value_desc = str(value)
            if isinstance(value, dict) or isinstance(value, list):
                value_desc = f"{type(value).__name__} with {len(value)} items"
                
            friendly_name = available_vars[var_name].get("friendly_name", var_name)
            
            msg = f"Imported variable '{var_name}' ('{friendly_name}') from {source_type} '{source_id}' as '{imported_as}' with value: {value_desc}"
        
        log_schedule(msg, publish_destination, now, output)
    else:
        # Log failure
        msg = f"Failed to import variable '{var_name}' from {source_type} '{source_id}': Variable not found"
        log_schedule(msg, publish_destination, now, output)
    
    return False  # Don't unload the schedule

def handle_export_var(instruction, context, now, output, publish_destination):
    """
    Export a variable to make it available to other schedulers.
    
    Args:
        instruction: The export_var instruction containing var_name, friendly_name, and scope
        context: The current context
        now: Current datetime
        output: List to append log messages to
        publish_destination: The current scheduler's publish destination ID
    
    Returns:
        bool: False (don't unload the schedule)
    """
    from routes.scheduler_utils import register_exported_var, remove_exported_var
    
    var_name = instruction["var_name"]
    friendly_name = instruction.get("friendly_name", var_name)
    scope = instruction["scope"]
    
    # Check if the variable exists in the current context
    if "vars" in context and var_name in context["vars"]:
        value = context["vars"][var_name]
        
        # If value is None, this is a delete operation
        if value is None:
            removed = remove_exported_var(var_name, publish_destination)
            if removed:
                msg = f"Removed export for variable '{var_name}' as it has null value"
                log_schedule(msg, publish_destination, now, output)
            else:
                msg = f"No export entry found for variable '{var_name}' to remove"
                log_schedule(msg, publish_destination, now, output)
        else:
            # Register the exported variable in the central registry
            register_exported_var(
                var_name=var_name,
                friendly_name=friendly_name,
                scope=scope,
                publish_destination=publish_destination,
                timestamp=now.isoformat()
            )
            
            # Log success
            value_desc = str(value)
            if isinstance(value, dict) or isinstance(value, list):
                value_desc = f"{type(value).__name__} with {len(value)} items"
                
            msg = f"Exported variable '{var_name}' as '{friendly_name}' to {scope} scope with value: {value_desc}"
            log_schedule(msg, publish_destination, now, output)
    else:
        # Log failure
        msg = f"Failed to export variable '{var_name}': Variable not found in current context"
        log_schedule(msg, publish_destination, now, output)
    
    return False  # Don't unload the schedule

def handle_reason(instruction, context, now, output, publish_destination):
    """
    Handle the 'reason' instruction which processes text and/or images using a reasoner.
    This replaces the older 'devise_prompt' instruction with more advanced capabilities.
    """
    # Get inputs - already processed with Jinja at instruction level
    text_input = instruction.get("text_input", "")
    image_inputs = instruction.get("image_inputs", [])
    reasoner_id = instruction.get("reasoner", "default")
    output_vars = instruction.get("output_vars", [])
    output_list = instruction.get("output_list")   # the whole outputs list in one var (e.g. a day's prompts)

    # text_input should already be processed with Jinja at instruction level
    # No need for additional processing here

    # If image_inputs is a string, it could be either a variable name or a string representation of a list
    if isinstance(image_inputs, str):
        # First check if it looks like a string representation of a list
        if image_inputs.strip().startswith('[') and image_inputs.strip().endswith(']'):
            # Try to parse it as a list
            try:
                import ast
                parsed_list = ast.literal_eval(image_inputs)
                if isinstance(parsed_list, list):
                    image_inputs = parsed_list
                else:
                    # If it didn't parse to a list, treat as variable name
                    var_value = context["vars"].get(image_inputs, [])
                    if isinstance(var_value, list):
                        image_inputs = var_value
                    elif isinstance(var_value, str) and var_value:
                        image_inputs = [var_value]
                    else:
                        image_inputs = []
            except (ValueError, SyntaxError):
                # If parsing failed, treat as variable name
                var_value = context["vars"].get(image_inputs, [])
                if isinstance(var_value, list):
                    image_inputs = var_value
                elif isinstance(var_value, str) and var_value:
                    image_inputs = [var_value]
                else:
                    image_inputs = []
        else:
            # Doesn't look like a list, treat as variable name
            var_value = context["vars"].get(image_inputs, [])
            if isinstance(var_value, list):
                image_inputs = var_value
            elif isinstance(var_value, str) and var_value:
                image_inputs = [var_value]
            else:
                image_inputs = []
    # If image_inputs is already a list (from Jinja expression), use it directly
    elif isinstance(image_inputs, list):
        # Filter out any None or empty string values
        image_inputs = [img for img in image_inputs if img]
    else:
        # For any other type, convert to empty list
        image_inputs = []

    # Validate that we have at least one output variable
    if not output_vars and not output_list:
        error_msg = "No output variables specified in reason instruction."
        log_schedule(error_msg, publish_destination, now, output)
        return False
    
    # Log the reasoning request
    log_msg = f"Reasoning with '{reasoner_id}' reasoner"
    if text_input:
        # If text input is too long, truncate it for the log
        if len(text_input) > 100:
            log_msg += f", text input: '{text_input[:100]}...'"
        else:
            log_msg += f", text input: '{text_input}'"
    if image_inputs:
        log_msg += f", with {len(image_inputs)} image inputs"
    log_schedule(log_msg, publish_destination, now, output)
    
    try:
        # Get the system prompt from the reasoner template file
        reasoner_template = f"data/reasoners/{reasoner_id}.txt.j2"
        
        # Build substitutions for templates
        subs = build_schema_subs()
        
        # Process the system prompt template with substitutions
        system_prompt = dict_substitute(reasoner_template, subs)
        
        # Get the schema template and process it with substitutions
        schema_template = "data/reasoner.schema.json.j2"
        schema_json = dict_substitute(schema_template, subs)
        
        try:
            schema = json.loads(schema_json)
        except Exception as e:
            error(f"Failed to parse schema template: {e}")
            schema = {
                "type": "object",
                "properties": {
                    "outputs": {
                        "type": "array",
                        "items": {
                            "type": "string"
                        }
                    },
                    "explanation": {
                        "type": "string"
                    }
                },
                "required": ["outputs"]
            }
        
        # Use OpenAI service to process the reasoning
        # task: which of config/llm.yaml's tasks answers (owner, 10 Dec: the studio's steps think, on a model the
        # everyday prompt work doesn't need). Without one, the prompt task as before.
        result = routes.openai.openai_prompt(
            user_prompt=text_input,
            system_prompt=system_prompt,
            schema=schema,
            images=image_inputs if image_inputs else None,
            task=(instruction.get("task") or "prompt")
        )
        
        # If the reasoner failed to produce valid outputs, create a fallback structure
        if not result or "outputs" not in result or not isinstance(result["outputs"], list):
            error_msg = f"Reasoning with '{reasoner_id}' failed to return valid outputs array."
            log_schedule(error_msg, publish_destination, now, output)
            if output_list:     # a list var keeps what it had rather than a fallback's placeholders
                return False

            # Fallback: choose the first image (if any) or NONE so execution can continue
            fallback_output = image_inputs[0] if image_inputs else "NONE"
            result = {
                "outputs": [fallback_output, "50%", "fallback selection"],
                "explanation": "OpenAI reasoning failed – fallback applied"
            }
        
        # Log the explanation if present
        if "explanation" in result and result["explanation"]:
            explanation = result["explanation"]
            # Truncate long explanations for the log
            log_explanation = explanation
            if len(explanation) > 300:
                log_explanation = explanation[:297] + "..."
            explanation_msg = f"Reasoner explanation: {log_explanation}"
            log_schedule(explanation_msg, publish_destination, now, output)
            
        # (Result validation/mapping should be handled by each specific reasoner or by downstream logic.)
        
        # Store each output variable in the context, mapping by position
        # Store only as many variables as we have outputs, up to the number requested
        for i, var_name in enumerate(output_vars):
            if i < len(result["outputs"]):
                context["vars"][var_name] = result["outputs"][i]
                var_log = f"Set {var_name} to result from '{reasoner_id}' reasoning (position {i+1})."
                log_schedule(var_log, publish_destination, now, output)
            else:
                var_error = f"Reasoner didn't return enough values for output variable '{var_name}' (position {i+1})."
                log_schedule(var_error, publish_destination, now, output)
        
        if output_list:
            context["vars"][output_list] = [str(o) for o in result["outputs"]]
            log_schedule(f"Set {output_list} to the {len(result['outputs'])} results from '{reasoner_id}'.",
                         publish_destination, now, output)

        # Handle history if specified
        history_var = instruction.get("history_var")
        if history_var:
            if history_var not in context["vars"]:
                context["vars"][history_var] = []
            
            # Add results to history with standardized fields
            history_entry = {
                "timestamp": now.strftime("%Y-%m-%d %H:%M:%S"),
                "type": "reason",
                "reasoner": reasoner_id,
                "outputs": {}
            }
            
            # Add a truncated/sanitized version of text_input if provided
            if text_input:
                # Check if text contains a history_var reference
                if history_var in text_input:
                    # Sanitize - remove any history references which cause recursion
                    import re
                    # This regex matches {{ history_var[...] }} patterns
                    pattern = re.compile(r'{{[^}]*' + re.escape(history_var) + r'\[[^}]*}}')
                    sanitized_input = pattern.sub("[history reference]", text_input)
                else:
                    sanitized_input = text_input
                
                # Truncate to reasonable length
                if len(sanitized_input) > 50:
                    sanitized_input = sanitized_input[:47] + "..."
                
                history_entry["text_input"] = sanitized_input
                
            # Add image inputs (references only, not the actual data)
            if image_inputs:
                history_entry["image_inputs"] = image_inputs
                
            # Add the outputs in a position-indexed format
            history_entry["outputs"] = {}
            for i, value in enumerate(result["outputs"]):
                if i < len(output_vars):
                    history_entry["outputs"][output_vars[i]] = value
                else:
                    history_entry["outputs"][f"output_{i+1}"] = value
            
            # Add explanation if provided
            if "explanation" in result:
                # Also truncate explanation to reasonable length
                explanation = result["explanation"]
                if len(explanation) > 100:
                    explanation = explanation[:97] + "..."
                history_entry["explanation"] = explanation
                
            # Add the entry to history
            context["vars"][history_var].append(history_entry)
            
            # Cap history size to prevent unlimited growth
            if len(context["vars"][history_var]) > MAX_HISTORY_SIZE:
                # Remove oldest entries first (keeping most recent MAX_HISTORY_SIZE entries)
                context["vars"][history_var] = context["vars"][history_var][-MAX_HISTORY_SIZE:]
                debug(f"Capped {history_var} at {MAX_HISTORY_SIZE} entries")
        
        success_msg = f"Completed reasoning with '{reasoner_id}' – outputs: {', '.join(result['outputs'])}"
        log_schedule(success_msg, publish_destination, now, output)
        
        return False
        
    except Exception as e:
        error_msg = f"Error in handle_reason: {str(e)}"
        log_schedule(error_msg, publish_destination, now, output)
        import traceback
        error(traceback.format_exc())
        # Final fallback to keep scheduler alive
        if image_inputs:
            context["vars"][output_vars[0]] = image_inputs[0]
            log_schedule(f"Fallback reasoner: set {output_vars[0]} to first image due to error", publish_destination, now, output)
        return False

def handle_log(instruction, context, now, output, publish_destination):
    """
    Simple handler to output a log message.
    Makes script debugging easier.
    
    Args:
        instruction: The log instruction containing the message
        context: The current context
        now: Current datetime
        output: List to append log messages to
        publish_destination: The current scheduler's publish destination ID
        
    Returns:
        bool: False (don't unload the schedule)
    """
    # Get the message - support both "message" key and "text" key
    message = instruction.get("message", instruction.get("text", ""))
    
    # If no message, use a default
    if not message:
        message = "[Empty log message]"
        
    # Output the message to the logs
    log_schedule(message, publish_destination, now, output)
    
    return False

def handle_throw_event(instruction, context, now, output, publish_destination):
    """
    Throw an event based on instruction parameters.
    Args:
        instruction: The throw_event instruction
        context: The current context
        now: Current datetime
        output: List to append log messages to
        publish_destination: The current scheduler's publish destination ID
    Returns:
        bool: False (don't unload the schedule)
    """
    from routes.scheduler_utils import throw_event
    from utils.logger import debug

    debug(f"handle_throw_event: Called with instruction: {instruction}")
    debug(f"handle_throw_event: Context publish_destination: {context.get('publish_destination', 'NOT_FOUND')}")

    # Get parameters from the instruction
    event_key = instruction["event"]
    scope = instruction.get("scope", publish_destination)  # Default to current destination 
    
    # Handle "current" special case
    if scope == "current":
        scope = publish_destination
        
    display_name = instruction.get("display_name")
    ttl = instruction.get("ttl", "60s")
    delay = instruction.get("delay")
    future_time = instruction.get("future_time")
    single_consumer = instruction.get("single_consumer", False)
    payload = instruction.get("payload")
    
    debug(f"handle_throw_event: event_key={event_key}, scope={scope}, publish_destination={publish_destination}")

    # Throw the event (let throw_event handle all scope logic)
    result = throw_event(
        scope=scope,
        key=event_key,
        ttl=ttl,
        delay=delay,
        future_time=future_time,
        display_name=display_name,
        payload=payload,
        single_consumer=single_consumer
    )

    # Log the action
    if result.get("status") == "queued":
        msg = f"Threw event '{event_key}' to scope '{scope}'"
        if display_name:
            msg += f" ({display_name})"
        if future_time:
            msg += f", active from {result.get('active_from', '')}"
        elif delay:
            msg += f", delayed by {delay}"
        log_schedule(msg, publish_destination, now, output)
    else:
        error_msg = f"Failed to throw event: {result.get('message', 'unknown error')}"
        log_schedule(error_msg, publish_destination, now, output)

    return False  # Don't unload the schedule

def _already_tagged(publish_destination, tag) -> bool:
    """Whether a picture in this screen's bucket carries the tag (generate's and import's unless_tagged)."""
    from routes.bucket_select import normalise_tag
    from routes.bucketer import ALLOWED_EXT, bucket_path, _tags_of
    want = normalise_tag(str(tag or ""))
    return bool(want) and any(f.is_file() and f.suffix.lower() in ALLOWED_EXT and want in _tags_of(f)
                              for f in bucket_path(publish_destination).iterdir())


LETTER_FONT = "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf"


def _letter(image, text):
    """A short line lettered across the foot of a picture: white on a dark band, sized to the picture."""
    from PIL import ImageDraw, ImageFont
    w, h = image.size
    size = max(24, int(h * 0.075))
    try:
        font = ImageFont.truetype(LETTER_FONT, size)
    except OSError:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)
    draw = ImageDraw.Draw(image, "RGBA")
    while draw.textlength(text, font=font) > w * 0.9 and size > 16:
        size = int(size * 0.92)
        font = ImageFont.truetype(font.path, size)
    tw = draw.textlength(text, font=font)
    band = int(size * 2.0)
    draw.rectangle([0, h - band, w, h], fill=(0, 0, 0, 150))
    draw.text(((w - tw) / 2, h - band + (band - size) / 2 - size * 0.12), text, font=font, fill=(255, 255, 255, 255))
    return image


def _fill_screen(image, box):
    """The whole photo, uncropped, on a picture the screen's own shape (owner, 2 Dec: a portrait photo post came out
    1805x2160, a strip down the middle of a 16:9 TV with its caption only that wide): fitted inside `box` (scaled up
    smoothly when smaller) over a blurred, darkened copy of itself filling the rest. Nothing is added to the photo."""
    from PIL import Image, ImageEnhance, ImageFilter
    W, H = box
    scale = min(W / image.width, H / image.height)
    fg = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.LANCZOS) \
        if abs(scale - 1) > 0.01 else image
    if fg.width >= W - 8 and fg.height >= H - 8:
        return fg.resize(box, Image.LANCZOS) if fg.size != box else fg
    cover = max(W / image.width, H / image.height) / 10                 # blurred at a tenth of the size, then scaled
    small = image.resize((max(1, round(image.width * cover)), max(1, round(image.height * cover))), Image.BILINEAR)
    left, top = (small.width - W // 10) // 2, (small.height - H // 10) // 2
    small = small.crop((left, top, left + W // 10, top + H // 10)).filter(ImageFilter.GaussianBlur(6))
    back = ImageEnhance.Brightness(small.resize(box, Image.BICUBIC)).enhance(0.55)
    back.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
    return back


VIDEO_EXT = (".mp4", ".mov", ".m4v", ".webm")
VIDEO_MAX_BYTES = 300 * 2**20
# How a posted video plays on the screen (owner, 2 Dec: "show it without cropping"): as it is, at real speed; it holds
# its last frame 3 s, cross-fades back to its first over 6 s and rests, the hold and the fade included, for twice its
# length (owner, 2 Dec: "10s between plays is too little") before it plays again (rest_s is set per video).
# `eased` tells the publisher not to render a screen clip's slow ease into it (routes/clip_ease.py).
POSTED_VIDEO_CLIP = {"eased": True, "pace": "natural", "returns": False, "posted": True}


def _probe_video(path):
    """(codec, pix_fmt, width, height, seconds) of a file's first video stream, or None when it has none."""
    import subprocess
    run = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=codec_name,pix_fmt,width,height:format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True, timeout=60)
    try:
        info_ = json.loads(run.stdout or "{}")
        st = (info_.get("streams") or [None])[0]
        if not st:
            return None
        return (st.get("codec_name"), st.get("pix_fmt"), int(st.get("width") or 0), int(st.get("height") or 0),
                float((info_.get("format") or {}).get("duration") or 0))
    except (ValueError, TypeError):
        return None


# a posted video's encode runs at idle priority (SCHED_IDLE: nice alone isn't enough under WSL), as the publisher's
_IDLE = ["chrt", "-i", "0"] if __import__("shutil").which("chrt") else ["nice", "-n", "19"]


def _video_fps(path):
    import subprocess
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True, timeout=60).stdout.strip()
    num, _, den = out.partition("/")
    try:
        return float(num) / float(den or 1)
    except (ValueError, ZeroDivisionError):
        return 30.0


def _screen_video(src, dst, clip, letter=""):
    """Make `dst`, an MP4 of a posted video `src`, on this machine (never sent out to be rendered; owner, 2 Dec: "just
    publish them"). Its picture is not cropped, and not scaled unless it wouldn't fit 4K once framed.
    With `letter` (owner, 2 Dec: "shouldn't there be some sort of caption on the video"): the video is framed on black
    to the screen's 16:9 at its own size and the line lettered across the foot of the frame, as a photo card's, then
    encoded here (x264, low priority, a keyframe a second). Without: H.264 4:2:0 is copied as it is, anything else
    re-encoded to H.264. Index first; its play info (rest: twice its length) in the MP4 comment tag. -> its duration."""
    import subprocess
    import tempfile
    from PIL import Image
    probe = _probe_video(src)
    if not probe:
        raise ValueError("no video in it")
    codec, pix, w, h, secs = probe
    rest = round(max(10.0, 2 * secs), 1)
    tag = ["-metadata", "comment=" + json.dumps({"clip": {**clip, "play_s": round(secs, 2), "rest_s": [rest, rest]}}),
           "-movflags", "+faststart"]
    audio = ["-map", "0:a:0?"]
    if not letter and codec == "h264" and pix in ("yuv420p", "yuvj420p"):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-map", "0:v:0", *audio, "-c", "copy", *tag,
                        "-f", "mp4", str(dst)], check=True, capture_output=True, timeout=600)
        return secs
    g = str(max(1, round(_video_fps(src))))
    enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-g", g, "-keyint_min", g,
           "-sc_threshold", "0", "-c:a", "aac", "-b:a", "160k"]
    if not letter:
        subprocess.run([*_IDLE, "ffmpeg", "-v", "error", "-y", "-i", str(src), "-map", "0:v:0", *audio,
                        "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", *enc, *tag, "-f", "mp4", str(dst)],
                       check=True, capture_output=True, timeout=1800)
        return secs
    # the frame: the screen's shape around the video at its own size (a portrait phone video: black either side)
    fw, fh = max(w, -(-h * 16 // 9)), max(h, -(-w * 9 // 16))
    scale = min(1.0, 3840 / fw, 2160 / fh)                 # only when the frame would be bigger than 4K
    fw, fh = int(fw * scale) // 2 * 2, int(fh * scale) // 2 * 2
    vw, vh = int(w * scale) // 2 * 2, int(h * scale) // 2 * 2
    with tempfile.TemporaryDirectory() as tmp:
        band = Path(tmp) / "letter.png"
        _letter(Image.new("RGBA", (fw, fh), (0, 0, 0, 0)), letter[:80]).save(band)
        graph = (f"[0:v]scale={vw}:{vh},pad={fw}:{fh}:(ow-iw)/2:(oh-ih)/2:black,setsar=1[f];"
                 f"[f][1:v]overlay=0:0:format=auto,format=yuv420p[v]")
        subprocess.run([*_IDLE, "ffmpeg", "-v", "error", "-y", "-i", str(src), "-i", str(band),
                        "-filter_complex", graph, "-map", "[v]", *audio, *enc, *tag, "-f", "mp4", str(dst)],
                       check=True, capture_output=True, timeout=3600)
    return secs


def _import_video(instruction, url, now, output, publish_destination):
    """import's video: a posted video into the bucket (not sent out to be rendered, not cropped; owner, 2 Dec), framed
    on black with `letter` across its foot, with the schedule's tags and metadata."""
    import tempfile
    from urllib.parse import urlparse
    from routes.api_v1 import inputs
    host = urlparse(url).hostname or "?"
    # the publisher takes a local source only from the media store or straight in the temp folder (its own downloads)
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as out_f:
        dst = Path(out_f.name)
    src = dst.with_name(dst.stem + ".posted")
    try:
        try:
            src.write_bytes(inputs.fetch(url, max_bytes=VIDEO_MAX_BYTES))
            secs = _screen_video(src, dst, POSTED_VIDEO_CLIP, str(instruction.get("letter") or "").strip())
        except Exception as e:
            log_schedule(f"Import: the video from {host} couldn't be had or played ({type(e).__name__}: "
                         f"{str(e)[-160:]})", publish_destination, now, output)
            return False
        meta = {"prompt": instruction.get("prompt") or instruction.get("letter") or "", "imported_from": host,
                "when_generated": now.isoformat(), "publish": False, "type": "video",
                "clip": {**POSTED_VIDEO_CLIP, "play_s": round(secs, 2), "rest_s": [round(max(10.0, 2 * secs), 1)] * 2},
                **(instruction.get("metadata") if isinstance(instruction.get("metadata"), dict) else {})}
        res = publish_to_destination(source=str(dst), publish_destination_id=publish_destination, silent=True,
                                     metadata=meta, update_published=False)
    finally:
        for f in (src, dst):
            f.unlink(missing_ok=True)
    name = (res.get("meta") or {}).get("filename") if res.get("success") else None
    if not name:
        log_schedule(f"Import failed: {res.get('error', 'not saved')}", publish_destination, now, output)
        return False
    from routes.bucketer import bucket_path
    _mark_generated([str(bucket_path(publish_destination) / name)], publish_destination, instruction.get("tags"),
                    None, publish_destination, now, output)
    log_schedule(f"Imported the video from {host} as {name} ({secs:.0f} s)", publish_destination, now, output)
    return False


def handle_import(instruction, context, now, output, publish_destination):
    """Put a picture from a public web address into this screen's bucket as it is (owner, 1 Dec: a post's own photo is
    shown as itself: "not randomly add people into images"): a 4K 16:9 picture with the whole photo fitted in it and
    a blurred copy of it behind (_fill_screen), with `letter` (a short line) lettered across its foot and nothing else changed, carrying the schedule's
    `tags` and `metadata`. A finished card (the event's `payload.finished`, or `finished` here) gets no lettering. `url` empty does nothing; `unless_tagged` as generate's."""
    url = str(instruction.get("url") or "").strip()
    if not url:
        log_schedule("Import: no picture given", publish_destination, now, output)
        return False
    if instruction.get("unless_tagged") and _already_tagged(publish_destination, instruction["unless_tagged"]):
        log_schedule(f"Not imported: a picture tagged {instruction['unless_tagged']} is already here",
                     publish_destination, now, output)
        return False
    import tempfile
    from io import BytesIO
    from urllib.parse import urlparse
    from PIL import Image, ImageOps
    from routes.api_v1 import inputs
    if instruction.get("video") or urlparse(url).path.lower().endswith(VIDEO_EXT):
        return _import_video(instruction, url, now, output, publish_destination)
    try:
        image = ImageOps.exif_transpose(Image.open(BytesIO(inputs.fetch(url))))
        image.load()
    except Exception as e:
        log_schedule(f"Import: the picture from {urlparse(url).hostname or '?'} couldn't be had ({type(e).__name__})",
                     publish_destination, now, output)
        return False
    image = _fill_screen(image.convert("RGB"), (3840, 2160))
    letter = str(instruction.get("letter") or "").strip()
    # A finished card (owner, 16 Dec: "baffled as to why screen-machine forcibly titles things"): the sender drew
    # the picture with its own words (e.g. the switch map's customer quotes, through screen-feed), so nothing is
    # lettered on it, whatever the schedule's `letter` says. Set by the event's `payload.finished` or the
    # instruction's own `finished`.
    ev = (context or {}).get("_event") or ((context or {}).get("vars") or {}).get("_event") or {}
    if instruction.get("finished") or (isinstance(ev, dict) and isinstance(ev.get("payload"), dict)
                                       and ev["payload"].get("finished")):
        letter = ""
    if letter:
        image = _letter(image, letter[:80])
    meta = {"prompt": instruction.get("prompt") or letter, "imported_from": urlparse(url).hostname,
            "when_generated": now.isoformat(), "publish": False,
            **(instruction.get("metadata") if isinstance(instruction.get("metadata"), dict) else {})}
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
        image.save(tmp.name, "JPEG", quality=92)
    try:
        res = publish_to_destination(source=tmp.name, publish_destination_id=publish_destination, silent=True,
                                     metadata=meta, update_published=False)
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass
    name = (res.get("meta") or {}).get("filename") if res.get("success") else None
    if not name:
        log_schedule(f"Import failed: {res.get('error', 'not saved')}", publish_destination, now, output)
        return False
    from routes.bucketer import bucket_path
    _mark_generated([str(bucket_path(publish_destination) / name)], publish_destination, instruction.get("tags"),
                    None, publish_destination, now, output)
    log_schedule(f"Imported the picture from {urlparse(url).hostname} as {name}", publish_destination, now, output)
    return False


def handle_tag(instruction, context, now, output, publish_destination):
    """Add tags, and optionally sidecar keys, to pictures (owner, 1 Dec: a day's chosen picture is tagged `approved`;
    a withdrawn card is tagged `withdrawn` and its window ended, kept rather than deleted).
    `files`: a path, a name in this screen's bucket, or a list of them; or `tagged`: every picture in this screen's
    bucket carrying that tag. Jinja; an empty one tags nothing. `tags`: words to add. `metadata`: keys to set (e.g.
    show_until)."""
    import ast
    from routes.bucketer import ALLOWED_EXT, bucket_path, _tags_of
    files = instruction.get("files")
    if isinstance(files, str):
        text = files.strip()
        try:
            files = ast.literal_eval(text) if text.startswith("[") else [text]
        except (ValueError, SyntaxError):
            files = [text]
    files = [str(f).strip() for f in (files or []) if f and str(f).strip()]
    if "tagged" in instruction:
        from routes.bucket_select import normalise_tag
        want = normalise_tag(str(instruction.get("tagged") or ""))
        folder = bucket_path(publish_destination)
        files += [str(f) for f in sorted(folder.iterdir()) if want and f.is_file()
                  and f.suffix.lower() in ALLOWED_EXT and want in _tags_of(f)]
    if not files:
        log_schedule("Tag: nothing to tag", publish_destination, now, output)
        return False
    meta = instruction.get("metadata") if isinstance(instruction.get("metadata"), dict) else None
    _mark_generated(files, publish_destination, instruction.get("tags"), meta, publish_destination, now, output)
    if meta:
        log_schedule(f"Set {', '.join(meta)} on {len(files)} picture(s)", publish_destination, now, output)
    return False


def handle_purge(instruction, context, now, output, publish_destination):
    """
    Handle the purge instruction to clean up a bucket.
    
    Args:
        instruction: The purge instruction, which may include:
            - days: Optional number of days for age-based filtering
            - include_favorites: Whether to include favorite files in purge
        context: The current context
        now: Current datetime
        output: List to append log messages to
        publish_destination: The bucket ID to purge
        
    Returns:
        bool: False (don't unload the schedule)
    """
    # Get parameters from the instruction
    days = instruction.get("days")
    include_favorites = instruction.get("include_favorites", False)
    # tag: only the pictures carrying it. An instruction that has a tag which comes out empty (a template that found
    # no value) removes NOTHING: without this it would fall back to emptying the whole bucket.
    tag = None
    if "tag" in instruction:
        from routes.bucket_select import normalise_tag
        tag = normalise_tag(str(instruction.get("tag") or ""))
        if not tag:
            log_schedule(f"Purge of bucket '{publish_destination}' skipped: its tag is empty", publish_destination, now, output)
            return False

    # Log what we're about to do
    msg = f"Purging bucket '{publish_destination}'" + (f" of pictures tagged {tag}" if tag else "")
    if days is not None:
        msg += f" for files older than {days} days"
    if not include_favorites:
        msg += " (keeping favorites)"
    else:
        msg += " (including favorites)"
    
    log_schedule(msg, publish_destination, now, output)
    
    try:
        # Call the actual purge_bucket function from bucketer
        result = bucketer_purge_bucket(
            publish_destination_id=publish_destination,
            include_favorites=include_favorites,
            days=days,
            **({"tag": tag} if tag else {}),
        )
        
        # Log the results
        deleted_count = len(result.get("removed", []))
        msg = f"Purged {deleted_count} files from bucket '{publish_destination}'"
        log_schedule(msg, publish_destination, now, output)
        
        return False  # Don't unload the schedule
        
    except Exception as e:
        error_msg = f"Error in handle_purge: {str(e)}"
        log_schedule(error_msg, publish_destination, now, output)
        import traceback
        error(traceback.format_exc())
        return False

def handle_publish(instruction, context, now, output, publish_destination):
    """
    Handle the publish instruction to display images on output devices.
    
    Args:
        instruction: The publish instruction containing:
            - source: Image path(s) or Jinja expression to publish
            - targets: List of destination IDs (default: current destination)
            - silent: Whether to suppress overlays (default: False)
        context: The current context
        now: Current datetime
        output: List to append log messages to
        publish_destination: The current scheduler's publish destination ID
        
    Returns:
        bool: False (don't unload the schedule)
    """
    from routes.publisher import publish_to_destination
    
    # Get images from source
    source = instruction.get("source")
    
    # Check for None or empty string
    if source is None or source == "":
        error_msg = "No 'source' specified for publish instruction"
        log_schedule(error_msg, publish_destination, now, output)
        return False
    
    # Handle both single image and list of images
    images = []
    if isinstance(source, list):
        # Filter out empty strings from list
        images = [img for img in source if img]
    elif source:
        images = [source]
    
    # Get targets (default to current destination)
    targets = instruction.get("targets", [publish_destination])
    if isinstance(targets, str):
        targets = [targets]
    
    # Get silent flag
    silent = instruction.get("silent", False)
    
    # Validate we have images to publish
    if not images:
        # Empty source - this is allowed for conditional publishing
        msg = "No images to publish (empty source) - skipping"
        log_schedule(msg, publish_destination, now, output)
        return False
    
    # Log what we're about to do
    msg = f"Publishing {len(images)} image(s) to {len(targets)} target(s)"
    if silent:
        msg += " (silent mode)"
    log_schedule(msg, publish_destination, now, output)
    
    # Publish each image to each target
    from routes.transitions import change_seconds
    published_count = 0
    change_s = 0.0
    for target in targets:
        for image_path in images:
            try:
                # Call publish_to_destination
                result = publish_to_destination(
                    source=image_path,
                    publish_destination_id=target,
                    silent=silent,
                    transition=bool(instruction.get("transition")),   # the one made ahead for this change, if any
                    clips=instruction.get("clips", True) is not False,
                )
                
                if result.get("success"):
                    published_count += 1
                    change_s = max(change_s, change_seconds((result.get("meta") or {}).get("transition")))
                    debug(f"Published {image_path} to {target}")
                else:
                    warning(f"Failed to publish {image_path} to {target}: {result.get('error', 'Unknown error')}")
                    
            except Exception as e:
                error_msg = f"Error publishing {image_path} to {target}: {str(e)}"
                log_schedule(error_msg, publish_destination, now, output)
                error(f"Traceback: {traceback.format_exc()}")
    
    # how long the change plays on the screen (its transition clip to its end, else the cross-fade): a following wait
    # can be just that
    # plus a beat, "{{ _change_s + 3 }}s" (the day's replay: one change after another, no set turns)
    if published_count:
        context.setdefault("vars", {})["_change_s"] = change_s

    # Log final result
    success_msg = f"Successfully published {published_count} image(s)"
    log_schedule(success_msg, publish_destination, now, output)
    
    return False  # Don't unload the schedule

# Delete the duplicate process_time_schedules function that was copied here 

def handle_overlay(instruction, context, now, output, publish_destination):
    """
    Handle the overlay instruction to display guidance text to the user.
    
    Args:
        instruction: The overlay instruction containing:
            - text: The text to display (supports Jinja expressions)
            - duration: How long to display the overlay in milliseconds (default: 5000)
        context: The current context
        now: Current datetime
        output: List to append log messages to
        publish_destination: The current scheduler's publish destination ID
        
    Returns:
        bool: False (don't unload the schedule)
    """
    from routes.display import send_overlay
    
    # Get parameters from the instruction - use raw instruction to avoid double Jinja processing
    text = instruction.get("text", "")
    duration_raw = instruction.get("duration", "1m")
    
    # Parse duration using the same utility as wait instruction
    from routes.scheduler_utils import parse_duration
    try:
        seconds = parse_duration(duration_raw, default_seconds=60)
        duration = seconds * 1000  # Convert to milliseconds for send_overlay
    except (ValueError, TypeError):
        duration = 60000  # Default fallback (1 minute in milliseconds)
    
    # A card of its own (owner, 15 Dec: the replay's details were tiny text in the guidance box): template names an
    # overlay file (routes/overlays), fields its values, each rendered as text is and passed upper-cased.
    template = instruction.get("template") or "overlay_guidance.html.j2"
    fields = instruction.get("fields") if isinstance(instruction.get("fields"), dict) else {}

    # Check for required text parameter
    if (not text or text.strip() == "") and not fields:
        error_msg = "No 'text' specified for overlay instruction"
        log_schedule(error_msg, publish_destination, now, output)
        return False
    
    # Log what we're about to do
    msg = f"Displaying overlay: '{text[:50]}{'...' if len(text) > 50 else ''}' for {duration}ms"
    log_schedule(msg, publish_destination, now, output)
    
    try:
        # The schema's substitutions, then the context's variables, rendered as every other instruction is (now(),
        # _event, _current_destination: process_jinja_template). dict_substitute had none of those, so a text using
        # now() failed and went to the screens as raw {{ }} (27 Nov, the replay's overlay).
        subs = build_schema_subs()
        subs.update(context.get('vars') or {})
        subs['QR_BASE64'] = get_qr(publish=publish_destination)
        subs['SCREEN_NAME'] = publish_destination
        subs['DURATION'] = duration // 1000
        ctx = {**context, 'vars': subs}
        rendered = {'TEXT': text}
        rendered.update({str(k).upper(): v for k, v in fields.items()})
        for k, v in list(rendered.items()):
            rendered[k] = process_jinja_template(v, ctx, publish_destination) if isinstance(v, str) else v

        # never put template code on a screen: a text that didn't render shows nothing
        for k, v in rendered.items():
            if not isinstance(v, (str, int, float)) or '{{' in str(v) or '{%' in str(v):
                error(f"overlay on {publish_destination}: {k} did not render, so no overlay: {str(v)[:120]!r}")
                log_schedule("Overlay not shown: its text did not render", publish_destination, now, output)
                return False

        # Send the overlay with the processed text
        send_overlay(
            html=template,
            screens=[publish_destination],
            duration=duration,
            substitutions=rendered,
            clear=True
        )
        
        success_msg = f"Successfully displayed overlay for {duration}ms"
        log_schedule(success_msg, publish_destination, now, output)
        
        return False  # Don't unload the schedule
        
    except Exception as e:
        error_msg = f"Error displaying overlay: {str(e)}"
        log_schedule(error_msg, publish_destination, now, output)
        import traceback
        error(traceback.format_exc())
        return False 

# === Room control (room_service / show_service; routes/room_client.py) ===
# The room decides: a schedule asks (source "schedule:<destination>") and the room's own rules (refusals, Auto's
# minimum stay) still apply. room_state reads the facts the room events bridge also sends as events.

def _as_bool(v) -> Optional[bool]:
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    if s in ("true", "on", "yes", "1"):
        return True
    if s in ("false", "off", "no", "0"):
        return False
    return None


def handle_set_mode(instruction, context, now, output, publish_destination):
    """Ask the room for a mode: {action: set_mode, mode: <key or Room page label>, reason?}. A destination in a room
    with its own modes (rooms.json "own_modes": true) asks its room's zone; any other, the site."""
    from routes import room_client
    mode = str(instruction.get("mode") or "").strip()
    zone = room_client.zone_of_screen(publish_destination)   # a room with its own modes: this screen's switches alone
    ok, detail = room_client.set_mode(mode, source=f"schedule:{publish_destination}", reason=instruction.get("reason"),
                                      **({"room": zone} if zone else {}))
    log_schedule(f"Room mode {mode!r}: " + (f"requested ({detail})" if ok else f"not changed: {detail}"),
                 publish_destination, now, output)
    return False


def handle_set_auto(instruction, context, now, output, publish_destination):
    """Turn Auto (the room listening and picking modes) on or off: {action: set_auto, on: true | false}."""
    from routes import room_client
    on = _as_bool(instruction.get("on"))
    if on is None:
        log_schedule(f"set_auto: 'on' must be true or false, got {instruction.get('on')!r}", publish_destination, now, output)
        return False
    ok, detail = room_client.set_auto(on)
    log_schedule(f"Auto {'on' if on else 'off'}: " + ("done" if ok else f"not changed: {detail}"),
                 publish_destination, now, output)
    return False


def handle_room_state(instruction, context, now, output, publish_destination):
    """Read the room into vars: room_mode, room_auto (true / false / null) and screen_layer ("art" / "live" / null,
    for this destination's screen). The same facts arrive as the events _room_mode, _room_auto and _screen_layer."""
    from routes import room_client
    vars_ = context.setdefault("vars", {})
    if not room_client.room_on():                 # no room_service here: the facts are unknown, not invented
        vars_["room_mode"] = vars_["room_auto"] = vars_["screen_layer"] = None
        log_schedule(f"Room state: not read ({room_client.ROOM_OFF})", publish_destination, now, output)
        return False
    facts = room_client.room_facts()
    vars_["room_mode"] = room_client.screen_mode(publish_destination, facts)   # its zone's mode, else the site's
    vars_["room_auto"] = facts.get("auto")
    vars_["screen_layer"] = (facts.get("screens", {}).get(publish_destination) or {}).get("layer")
    log_schedule(f"Room state: mode {vars_['room_mode']}, Auto {vars_['room_auto']}, this screen {vars_['screen_layer']}",
                 publish_destination, now, output)
    return False
