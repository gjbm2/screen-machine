"""
Generate handler - Utilities for generating content from other content
"""
import os
from pathlib import Path
import tempfile
import cv2
import logging
import json
import requests
import time
from PIL import Image
from io import BytesIO

from flask import send_file
from utils.logger import info, error, warning, debug
from routes.bucketer import _append_to_bucket
from routes.generate_utils import throw_user_interacting_event, process_generate_image_request, save_to_recent

def calculate_generation_cost(seconds_taken, workflow_id=None, runpod_id=None, default_cost_per_second=0.000584,
                              billing=None):
    """
    Calculate the cost of image generation.

    With the job's provisional bill (routes.jobs.runpod_api.billing: executionTime plus the billed cold start, at the
    serverless rate of the GPU used), that. Otherwise seconds_taken at the workflow's cost_per_second (else the
    default). routes.jobs.billing later replaces it with the job's share of RunPod's hourly bill.

    Args:
        seconds_taken: Number of seconds the generation took
        workflow_id: Optional workflow ID to look up specific cost rate
        runpod_id: RunPod endpoint ID
        default_cost_per_second: Default cost per second (USD) if RunPod's bill can't be worked out
        billing: routes.jobs.runpod_api.billing() for the finished job, or None

    Returns:
        Cost in GBP
    """
    try:
        # Static exchange rate: 1 GBP = 1.3 USD
        FX_RATE_USD_TO_GBP = 1 / 1.3

        if billing:
            info(f"RunPod bill for {runpod_id}: {billing.get('how')}")
            return round(billing["usd"] * FX_RATE_USD_TO_GBP, 6)
        if runpod_id:
            warning(f"RunPod bill for {runpod_id} unknown; estimating from the time taken")

        cost_per_second_usd = default_cost_per_second

        # Otherwise the workflow's own rate, if it has one
        if workflow_id:
            # Import locally to avoid circular imports
            from routes.utils import findfile, _load_json_once
            
            # Load the workflows config
            workflow_config = _load_json_once("workflow", "workflows.json")
            
            # Find the matching workflow
            for workflow in workflow_config:
                if workflow.get("id") == workflow_id:
                    # Use the workflow's cost_per_second if specified
                    workflow_cost = workflow.get("cost_per_second")
                    if workflow_cost:
                        cost_per_second_usd = workflow_cost
                        info(f"Using workflow-specific cost rate: ${cost_per_second_usd:.6f}/second")
                        break
        
        # Convert USD cost to GBP
        cost_per_second_gbp = cost_per_second_usd * FX_RATE_USD_TO_GBP
        
        # Calculate and return the final cost in GBP
        return round(seconds_taken * cost_per_second_gbp, 6)
    except Exception as e:
        error(f"Error calculating generation cost: {e}")
        # Return default calculation if there's an error
        return round(seconds_taken * default_cost_per_second * (1/1.3), 6)

def jpg_from_mp4_handler(mp4_path):
    """
    Extract the first frame from an MP4 file and return it as a JPG.
    
    Args:
        mp4_path: Path to the MP4 file
        
    Returns:
        Flask response with the JPG image
    """
    temp_path = None
    try:
        debug(f"Extracting first frame from: {mp4_path}")
        
        # Convert string path to Path object if needed
        if isinstance(mp4_path, str):
            mp4_path = Path(mp4_path)
            
        # Check if the file exists
        if not mp4_path.exists():
            error(f"MP4 file not found: {mp4_path}")
            return "File not found", 404, {"Content-Type": "text/plain"}
            
        # Open the video file
        video = cv2.VideoCapture(str(mp4_path))
        
        # Check if video opened successfully
        if not video.isOpened():
            error(f"Failed to open MP4 file: {mp4_path}")
            return "Failed to open video file", 500, {"Content-Type": "text/plain"}
        
        # Read the first frame
        success, frame = video.read()
        if not success:
            error(f"Failed to read frame from MP4: {mp4_path}")
            return "Failed to read frame from video", 500, {"Content-Type": "text/plain"}
        
        # Release the video file
        video.release()
        
        # No need to convert BGR to RGB since cv2.imwrite expects BGR
        # We'll just use the frame as is
        
        # Create a temporary file for the JPG
        with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as temp_file:
            temp_path = temp_file.name
            
        # Save the frame as a JPG
        cv2.imwrite(temp_path, frame)
        
        # Return the JPG file
        debug(f"Successfully extracted frame to: {temp_path}")
        return send_file(
            temp_path, 
            mimetype='image/jpeg', 
            as_attachment=False,
            # Add custom cleanup callback to delete the temp file 
            # after response is sent
            download_name=f"frame_{os.path.basename(mp4_path)}.jpg"
        )
        
    except Exception as e:
        # Clean up the temp file if there was an error
        if temp_path and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except:
                pass  # Ignore errors in cleanup
        error(f"Error extracting frame from MP4: {e}")
        return f"Error extracting frame: {e}", 500, {"Content-Type": "text/plain"}
    
    # The temp file cleanup is handled by the endpoint function 

def handle_image_generation(input_obj, wait=False, source="api", job_ids_out=None, **kwargs):
    """
    Core image generation logic that performs actual generation.
    
    This is a lower-level function that:
    1. Creates one tracker job per (target x batch image) (routes/jobs, docs/JOBS.md)
    2. Handles prompt refinement via OpenAI
    3. Manages image generation workflows
    4. Creates and manages generation threads
    
    Called by both API handlers and internal components.
    
    Args:
        input_obj: Dictionary containing data for generation
        wait: Whether to wait for generation threads to complete
        source: Who asked: generator | scheduler | alexa | api
        job_ids_out: Optional list; the ids of the jobs made are appended to it
        **kwargs: Additional keyword arguments to pass to routes.generate.start
        
    Returns:
        If wait=True, the successful results (each carries its job_id); failed jobs' reasons are on
        the tracker under the batch_id. Otherwise None.
    """
    # Import necessary modules
    import threading
    import uuid
    import json
    from routes.utils import build_schema_subs, resolve_runtime_value, dict_substitute, _load_json_once
    import routes.openai
    import routes.generate
    import utils.logger
    from utils.logger import info, error, warning, debug
    from routes.jobs import get_tracker
    from routes.jobs.workflows import workflow_meta, workflow_kind, target_name
    
    subs = build_schema_subs()
       
    # ------------------------------------------------------------------
    # Batch handling (how many separate images to generate?)
    # ------------------------------------------------------------------
    # Batch can be supplied either through the incoming *data* payload or
    # via keyword arguments (e.g. params from the API).  We take whichever
    # is provided **first** – kwargs overrides the data payload – and fall
    # back to 1 if nothing specified.
    #
    # We pop it out of *kwargs* so that it is NOT forwarded to the lower
    # layers (routes.generate.start).  This ensures we create <batch>
    # separate jobs here rather than relying on the workflow to batch.
    # ------------------------------------------------------------------
    batch_size = 1  # default

    # Pull from kwargs if present – this takes priority
    if "batch" in kwargs and kwargs["batch"] is not None:
        try:
            batch_size = int(kwargs.pop("batch"))
        except (TypeError, ValueError):
            batch_size = 1

    # Otherwise fall back to data["batch"] if supplied
    elif isinstance(input_obj.get("data", {}).get("batch"), (int, str)):
        try:
            batch_size = int(input_obj.get("data", {}).get("batch", 1))
        except (TypeError, ValueError):
            batch_size = 1

    # Sanity-check
    if batch_size < 1:
        batch_size = 1

    utils.logger.info(f"[handle_image_generation] Requested batch size = {batch_size}")

    data = input_obj.get("data", {})
    prompt = data.get("prompt", None)
    user_refiner = data.get("refiner")  # User-specified refiner (may be None)
    user_workflow = data.get("workflow")  # User-specified workflow (may be None)
    images = data.get("images", [])
    batch_id = data.get("batch_id") or str(uuid.uuid4())  # Generate a batch_id if not provided
    placeholders = data.get("placeholders") if isinstance(data.get("placeholders"), list) else []

    # ------------------------------------------------------------------
    # Implement proper default resolution hierarchy:
    # 1. User preferences always take priority
    # 2. If user specifies refiner but no workflow, use refiner's default-workflow
    # 3. If user specifies workflow but no refiner, use workflow's default-refiner
    # 4. If user specifies neither, use system defaults at the last moment
    # ------------------------------------------------------------------
    
    refiner = user_refiner
    workflow = user_workflow
    
    # If user specified a refiner but no workflow, try to get the refiner's default workflow
    if user_refiner and not user_workflow:
        try:
            refiners_data = _load_json_once("refiner", "refiners.json")
            refiner_config = next((r for r in refiners_data if r.get("id") == user_refiner), None)
            if refiner_config and refiner_config.get("default-workflow"):
                workflow = refiner_config["default-workflow"]
                utils.logger.info(f"Using refiner's default workflow: {workflow}")
        except Exception as e:
            utils.logger.warning(f"Failed to load refiner default workflow: {e}")
    
    # If user specified a workflow but no refiner, try to get the workflow's default refiner
    if user_workflow and not user_refiner:
        try:
            workflows_data = _load_json_once("workflow", "workflows.json")
            workflow_config = next((w for w in workflows_data if w.get("id") == user_workflow), None)
            if workflow_config and workflow_config.get("default-refiner"):
                refiner = workflow_config["default-refiner"]
                utils.logger.info(f"Using workflow's default refiner: {refiner}")
        except Exception as e:
            utils.logger.warning(f"Failed to load workflow default refiner: {e}")

    # NOTE: We still don't apply system defaults here. We want the refiner to be
    # free to suggest an appropriate workflow first. System defaults will be added
    # only after the refiner stage if none has been chosen.

    # Get "targets" from input data
    targets = data.get("targets", [])

    # If it's a string (possibly comma-separated), split and clean it
    if isinstance(targets, str):
        targets = [t.strip() for t in targets.split(",") if t.strip()]

    # Ensure it's a list at this point
    targets = targets if isinstance(targets, list) else [targets]

    # Final fallback if empty
    publish_targets = targets if targets else [None]

    if not prompt and not images:
        return None
    
    # Build the dictionary that will be passed into the refiner.  Only include
    # the workflow key if the caller explicitly provided one – otherwise leave
    # it out so that the refiner can decide which workflow to apply.
    input_dict = {"prompt": prompt}
    if workflow:
        input_dict["workflow"] = workflow
    # a video's length and its sound, so the helper paces the action to the time and writes the sound asked for
    for key, name in (("video_seconds", "seconds"), ("sound", "sound")):
        if kwargs.get(key) not in (None, ""):
            input_dict[name] = kwargs[key]
    # what was already made here, for the refiner to stay away from (a schedule's generate `avoid_recent`; owner,
    # 1 Dec): beside the prompt, never in it, so the prompt kept and shown with the picture is only what was asked
    recent = data.get("recent")
    if isinstance(recent, list) and recent:
        input_dict["recent"] = [str(r) for r in recent if r][-60:]

    utils.logger.debug(f"****input_dict {input_dict}")
    utils.logger.info(f"Resolved refiner: {refiner}, workflow: {workflow}")
    
    # AUTO-REFINER RESOLUTION: If no refiner specified, apply intelligent auto-selection
    if not refiner:
        try:
            refiners_data = _load_json_once("refiner", "refiners.json")
            
            # Check if we have images to determine auto-selection strategy
            has_images = images and len(images) > 0
            
            if has_images:
                # Images provided: look for image-capable refiners (with uploadimages > 0)
                image_refiners = [r for r in refiners_data if r.get("uploadimages", 0) > 0 and r.get("alexavisible", False)]
                if image_refiners:
                    # Prefer 'adapt' refiner for image editing if available
                    adapt_refiner = next((r for r in image_refiners if r.get("id") == "adapt"), None)
                    if adapt_refiner:
                        refiner = adapt_refiner["id"]
                        utils.logger.info(f"Auto-selected 'adapt' refiner for image editing: {refiner}")
                    else:
                        # Otherwise use first available image refiner
                        refiner = image_refiners[0]["id"]
                        utils.logger.info(f"Auto-selected image-capable refiner: {refiner}")
                else:
                    # No image refiners found, use default refiner
                    default_refiner = next((r for r in refiners_data if r.get("default", False)), None)
                    if default_refiner:
                        refiner = default_refiner["id"]
                        utils.logger.info(f"Auto-selected default refiner (no image refiners available): {refiner}")
            else:
                # No images: use default text refiner
                default_refiner = next((r for r in refiners_data if r.get("default", False)), None)
                if default_refiner:
                    refiner = default_refiner["id"]
                    utils.logger.info(f"Auto-selected default refiner (no images): {refiner}")
                    
        except Exception as e:
            utils.logger.warning(f"Failed to auto-select refiner: {e}")

    # Resolve the refiner to its system prompt (if any)
    corrected_refiner = None
    if refiner:
        corrected_refiner = resolve_runtime_value("refiner", refiner, return_key="system_prompt")
    
    # Get images required by the refiner
    images_required = 0
    if refiner:
        images_required = resolve_runtime_value("refiner", refiner, return_key="uploadimages") or 0
    
    # Normalize input images list
    images = images or []
    prepared_images = []

    if images_required == 1:
        if len(images) >= 1:
            prepared_images = [images[0]]
    elif images_required == 2:
        if len(images) >= 2:
            prepared_images = [images[0], images[1]]
        elif len(images) == 1:
            # Don't duplicate the same image - treat as single image case
            prepared_images = [images[0]]
            # Override images_required to reflect actual usage
            images_required = 1
    else:
        prepared_images = []  # none required
       
    utils.logger.info(f"> Using refiner: '{refiner}' -> '{corrected_refiner}'")

    # ------------------------------------------------------------------
    # One tracker job per image (publish_target x batch), made now so the
    # refining below is already tracked. The generator page's placeholders
    # map onto the batch images in order.
    # ------------------------------------------------------------------
    tracker = get_tracker()
    destinations = [resolve_runtime_value("destination", t) if t is not None else None
                    for t in publish_targets]
    jobs = []  # (job_id, destination)
    for destination in destinations:
        for i in range(batch_size):
            placeholder = placeholders[i] if i < len(placeholders) and isinstance(placeholders[i], dict) else {}
            batch_index = placeholder.get("batch_index")
            job = tracker.create(
                prompt=prompt or "", source=source, target=destination,
                target_name=target_name(destination), batch_id=batch_id,
                batch_index=batch_index if isinstance(batch_index, int) else i,
                placeholder_id=placeholder.get("placeholder_id"),
                workflow=workflow, refiner=refiner,
                kind=workflow_kind(workflow_meta(workflow)) if workflow else "image",
                message="Refining the prompt" if corrected_refiner is not None else "Preparing")
            jobs.append((job["id"], destination))
            if job_ids_out is not None:
                job_ids_out.append(job["id"])

    try:
        corrected_workflow, refined_prompt, final_prompt, *rest = _refine(
            data, prompt, workflow, images, corrected_refiner, images_required, prepared_images,
            input_dict, subs)
        framing = rest[0] if rest else {}
        if framing:
            refined_prompt, final_prompt = number_pictures(refined_prompt, framing), number_pictures(final_prompt, framing)
    except Exception as e:
        reason = str(e).strip().splitlines()[0][:300] if str(e).strip() else type(e).__name__
        for job_id, _ in jobs:
            tracker.fail(job_id, f"Refining the prompt failed: {reason}")
        raise

    for job_id, _ in jobs:
        tracker.update(job_id, refined_prompt=final_prompt, workflow=corrected_workflow,
                       kind=workflow_kind(workflow_meta(corrected_workflow)), message="Preparing")

    # ------------------------------------------------------------------
    # Extract workflow-specific parameters from data and add to base_kwargs
    # ------------------------------------------------------------------
    # Extract skip-upscaling parameter if present
    skip_upscaling = data.get("skip-upscaling")
    if skip_upscaling is not None:
        utils.logger.info(f"Found skip-upscaling parameter: {skip_upscaling}")

    # ------------------------------------------------------------------
    # Prepare common kwargs that will be sent to each generator invocation
    # ------------------------------------------------------------------
    base_kwargs = kwargs.copy()
    base_kwargs.pop("publish_destination", None)  # Do not allow callers to override this here
    base_kwargs.pop("job_id", None)                   # Each thread gets its own
    base_kwargs["images"] = images                    # ensure images list is passed downstream
    base_kwargs["batch_id"] = batch_id
    if framing:
        base_kwargs["images"], base_kwargs["shape"] = framing_for(images, framing, base_kwargs.get("shape"))
        utils.logger.info(f"Framing {framing}: shape {base_kwargs['shape']}")
    
    # Add workflow-specific parameters
    if skip_upscaling is not None:
        base_kwargs["skip-upscaling"] = skip_upscaling

    # Add maxwidth/maxheight from data if present (for DOWNSCALER template replacement)
    if "maxwidth" in data:
        base_kwargs["maxwidth"] = data["maxwidth"]
    if "maxheight" in data:
        base_kwargs["maxheight"] = data["maxheight"]

    # Add silent parameter from data if present
    if "silent" in data:
        base_kwargs["silent"] = data["silent"]

    # A clip's still: its name in the bucket and its full-size copy (async_amimate; routes/clips.py); a scheduled
    # picture's transition (routes/transitions.py)
    for key in ("still", "still_image", "pace", "space", "transition", "continuous"):
        if data.get(key):
            base_kwargs[key] = data[key]

    # ✨ Remove the seed if batch_size > 1 so that each run gets its own
    #     random seed (generate.start will assign a random default).
    if batch_size > 1:
        base_kwargs.pop("seed", None)

    # One thread per job
    threads = []
    results = [None] * len(jobs)  # Pre-size so we can keep ordering stable

    for index, (job_id, destination) in enumerate(jobs):
        if destination:
            utils.logger.info(f"> For destination: {destination}")

        def thread_fn(index=index, job_id=job_id, destination=destination):
            try:
                result = routes.generate.start(
                    prompt=final_prompt,
                    workflow=corrected_workflow,
                    publish_destination=destination,
                    job_id=job_id,
                    **base_kwargs
                )
                
                # Add the resolved refiner information to the result
                if result and isinstance(result, dict):
                    result["actual_refiner"] = refiner  # Original refiner request
                    result["actual_corrected_refiner"] = corrected_refiner  # Resolved refiner
                    result["actual_refined_prompt"] = refined_prompt  # The refined prompt
                    result["actual_final_prompt"] = final_prompt  # The final prompt used
                
                results[index] = result  # Store result in shared list
            except Exception as e:
                utils.logger.error(f"Generation job failed: {e}")
                # start() has already ended the job as failed; this is a backstop
                tracker.fail(job_id, str(e) or type(e).__name__)
                # This catch swallows the exception (results[index]=None is
                # silently filtered later), so alert before it vanishes
                from utils.alerts import alert
                alert("generation.job_failed", f"Generation job failed: {e}",
                      exc=e,
                      context={"destination": destination,
                               "workflow": corrected_workflow,
                               "job_id": job_id})
                results[index] = None

        thread = threading.Thread(target=thread_fn, name=f"gen-{job_id}")
        thread.start()
        threads.append(thread)

    utils.logger.info(f" * Spawned {len(threads)} generator threads.")

    # if we need to wait until the end, do so
    if wait:
        for t in threads:
            t.join()
        utils.logger.info(" * All generator threads completed.")
        # Filter out any failed runs (None) just in case
        return [r for r in results if r is not None]
    else:
        return None


def _refine(data, prompt, workflow, images, corrected_refiner, images_required, prepared_images,
            input_dict, subs):
    """Refine (OpenAI), choose the workflow and translate if asked. Returns
    (corrected_workflow, refined_prompt, final_prompt, framing): framing is the adapt refiner's {"canvas": "A" | "B" |
    "none", "shape": ...} for an edit of uploaded pictures (see framing_for), else {}."""
    import json
    import routes.openai
    import utils.logger
    from routes.utils import resolve_runtime_value, dict_substitute, _load_json_once
    from utils.llm import LLMError

    # Refine if needed
    if corrected_refiner is not None:
        # A refiner with its own answer (refiner-<name>.schema.json.j2, e.g. adapt's canvas and shape), else enrich's
        own_schema = corrected_refiner.replace(".txt.j2", ".schema.json.j2").replace(".txt", ".schema.json.j2")
        try:
            schema = json.loads(dict_substitute(own_schema, subs)) if own_schema != corrected_refiner else None
        except Exception:
            schema = None
        if images_required and len(prepared_images) == 2:
            input_dict = {**input_dict, "pictures": "Two pictures are attached: A (uploaded first), then B."}
        system_prompt = dict_substitute(corrected_refiner, subs)
        if 'the input\'s "cast"' in system_prompt:    # _prompt_form: a fresh random cast (routes.utils.casting)
            input_dict = {**input_dict, "cast": subs.get("CASTING")}
        openai_args = {
            "user_prompt": json.dumps(input_dict),
            "system_prompt": system_prompt,
            "schema": schema or json.loads(dict_substitute("refiner-enrich.schema.json.j2", subs))
        }
        # A workflow the caller named is always a choice, even one the refiners are not offered (video: h3-i2v)
        body = openai_args["schema"].get("parameters") or openai_args["schema"]
        enum = ((body.get("properties") or {}).get("workflow") or {}).get("enum")
        if workflow and isinstance(enum, list) and workflow not in enum:
            enum.append(workflow)
        
        if images_required:
            openai_args["images"] = prepared_images
            utils.logger.debug(f"[handle_image_generation] {len(prepared_images)} image(s) prepared for OpenAI prompt.")

        utils.logger.debug(f"[handle_image_generation] Calling openai_prompt with args:")
        
        # Create a sanitized version of openai_args for logging (remove base64 image data)
        log_args = openai_args.copy()
        if "images" in log_args:
            log_args["images"] = [
                {
                    "name": img.get("name", "unknown"),
                    "image": f"<base64_data_{len(img.get('image', ''))}chars>" if isinstance(img, dict) and "image" in img else "<image_data>"
                }
                for img in log_args["images"]
            ]
        
        utils.logger.debug(json.dumps(log_args, indent=2)[:1000])  # Now safe to log without base64 overflow

        
        try:
            refined_output = routes.openai.openai_prompt(**openai_args)
        except LLMError as e:
            # Every prompt model failed (down, timed out): the user's own words go to the image model. A safety block
            # (Gemini's PROHIBITED_CONTENT / CSAM classes) is final and is not passed through.
            if e.blocked:
                raise
            utils.logger.warning(f"[handle_image_generation] refiner unavailable ({e}); using the prompt as given")
            refined_output = {}
        refined_prompt = (refined_output or {}).get("full_prompt", prompt)
        # No implicit censorship (owner, 17 Nov): what the request asked for must survive the rewrite, except in a
        # refiner that censors on purpose (refiners.json "censored", e.g. Nous for the-beast)
        refiner_entry = next((r for r in _load_json_once("refiner", "refiners.json")
                              if r.get("system_prompt") == corrected_refiner), {})
        if refined_output and not refiner_entry.get("censored"):
            from routes.prompt_guard import guard, trim_figure
            if refined_output.get("focus") == "figure":
                refined_prompt = trim_figure(refined_prompt)
            refined_prompt, lost = guard(prompt, refined_prompt, refined_output.get("must_keep"))
            if lost:
                utils.logger.warning(f"[handle_image_generation] the refiner dropped {lost}; the request's own words "
                                     f"are put in front of its prompt")
    else:
        refined_output = {}
        refined_prompt = prompt
        
    # Determine final workflow
    if corrected_refiner is not None:
        # Refiner was used - check if it suggested a workflow
        corrected_workflow = resolve_runtime_value(
            category="workflow", 
            input_value=refined_output.get("workflow", workflow),
            return_key="id", 
            match_key="id"
        )
    else:
        # No refiner used - use the workflow we determined earlier
        corrected_workflow = resolve_runtime_value(
            category="workflow", 
            input_value=workflow,
            return_key="id", 
            match_key="id"
        )
    
    # SOPHISTICATED AUTO-RESOLUTION: If everything above still left us without a workflow,
    # apply intelligent auto-selection based on whether images are provided
    if not corrected_workflow:
        try:
            workflows = _load_json_once("workflow", "workflows.json")
            
            # Check if we have images to determine auto-selection strategy
            has_images = images and len(images) > 0
            
            if has_images:
                # Images provided: select first workflow that supports image input
                image_workflow = next((w for w in workflows if w.get("input") and "image" in w.get("input", [])
                                       and not w.get("hidden")), None)
                if image_workflow:
                    corrected_workflow = image_workflow["id"]
                    utils.logger.info(
                        f"Auto-selected image-capable workflow (images provided): {corrected_workflow}"
                    )
                else:
                    # Fallback to default if no image workflows found
                    default_workflow = next((w for w in workflows if w.get("default", False)), None)
                    if default_workflow:
                        corrected_workflow = default_workflow["id"]
                        utils.logger.warning(
                            f"No image-capable workflows found – falling back to default: {corrected_workflow}"
                        )
            else:
                # No images: use default text-to-image workflow
                default_workflow = next((w for w in workflows if w.get("default", False)), None)
                if default_workflow:
                    corrected_workflow = default_workflow["id"]
                    utils.logger.info(
                        f"Auto-selected default workflow (no images): {corrected_workflow}"
                    )
            
            # Final safety check
            if not corrected_workflow:
                utils.logger.error("No suitable workflow found for auto-selection – generation may fail.")
                
        except Exception as e:
            utils.logger.error(f"Failed to load workflows for auto-selection: {e}")

    # Translate prompt into Chinese if required (for WAN)
    translate = data.get("translate") if "data" in locals() else False
    if translate: 
        openai_args = {
            "user_prompt": refined_prompt,
            "system_prompt": dict_substitute("prompt-translate.txt", subs)
        }
        try:
            final_prompt = routes.openai.openai_prompt(**openai_args)
            utils.logger.info(f"Translated: {refined_prompt} to {final_prompt}")
        except LLMError as e:
            if e.blocked:
                raise
            utils.logger.warning(f"[handle_image_generation] translation unavailable ({e}); sending it untranslated")
            final_prompt = refined_prompt
    else:
        final_prompt = refined_prompt

    framing = {k: refined_output[k] for k in ("canvas", "shape") if isinstance(refined_output, dict) and k in refined_output}
    return corrected_workflow, refined_prompt, final_prompt, framing


def number_pictures(prompt, framing):
    """The adapt refiner's "image A" / "image B" (upload order) as the model's image 1 / image 2 (the canvas is
    image 1). The refiner names the pictures by letter because, asked to number them itself, it often numbered them in
    upload order while putting the canvas first (19 Nov eval)."""
    import re
    if not prompt:
        return prompt
    number = {"A": "2", "B": "1"} if framing.get("canvas") == "B" else {"A": "1", "B": "2"}
    return re.sub(r"\b(image|picture|photo)\s+([AB])\b", lambda m: f"{m.group(1)} {number[m.group(2)]}", prompt)


def framing_for(images, framing, shape):
    """Two pictures to edit, ordered so the result is built on the right one (owner, 19 Nov: 'add this person into
    the painting', 'replace that woman with this one', 'render this in the style of this painting'): Qwen 2.1 builds
    its result on image 1 and keeps its frame and shape, and the adapt refiner names that picture (canvas A or B, or
    none for a new scene) and writes its prompt with the canvas as image 1. Returns (images, shape): the canvas first;
    the shape the user chose, else for a new scene the refiner's (landscape, portrait or square), else the canvas's
    own (None)."""
    from routes import reframe
    images = list(images or [])
    if framing.get("canvas") == "B" and len(images) >= 2:
        images = [images[1], images[0]] + images[2:]
    if shape in (None, "", "auto") and framing.get("canvas") == "none" and framing.get("shape") in reframe.SHAPES:
        shape = framing["shape"]
    return images, (None if shape == "auto" else shape)

def async_combine(targets, obj = {}, source="api"):
    """
    Process combination for exactly two targets.
    This function combines images from two targets by:
    1. Taking the first two targets (A and B)
    2. Combining A+B -> publish to A
    3. Combining B+A -> publish to B
    
    Args:
        targets: List of target IDs (should contain exactly 2 targets)
        obj: Optional dictionary with additional configuration
        source: Who asked, for the job tracker (alexa | scheduler | api)
        
    Returns:
        None
    """
    # Import necessary modules
    from utils.logger import info, error, warning, debug
    from routes.utils import get_image_from_target, resolve_runtime_value
    import threading
    
    result = obj
    result.setdefault("data", {}).setdefault(
        "targets",
        targets if isinstance(targets, list) else []
    )

    # Ensure we have exactly 2 targets
    if not targets or len(targets) < 2:
        warning("Combine: requires exactly 2 targets, insufficient targets provided")
        return None
    
    # Take only the first two targets
    target_a = targets[0]
    target_b = targets[1]
    
    info(f"Combine: processing targets {target_a} and {target_b}")
    
    # Get images from both targets
    image_a = get_image_from_target(target_a)
    image_b = get_image_from_target(target_b)
    
    if not image_a:
        warning(f"Combine: no current image found for target A ({target_a})")
    if not image_b:
        warning(f"Combine: no current image found for target B ({target_b})")
        
    # If we don't have both images, we can't combine
    if not image_a or not image_b:
        missing_targets = []
        if not image_a:
            missing_targets.append(target_a)
        if not image_b:
            missing_targets.append(target_b)
        warning(f"Combine: cannot proceed without images from both targets. Missing images from: {', '.join(missing_targets)}")
        return None
    
    # Prepare the combination prompt
    combination_prompt = result.get("data", {}).get("prompt", "")
    
    # Create combination A+B -> publish to A
    info(f"Combine: creating A+B combination for target {target_a}")
    target_a_result = {
        "intent": "combine",
        "data": {
            "prompt": combination_prompt,
            "refiner": "adapt",  # Use adapt refiner for combination
            "targets": [target_a],  # Publish to target A
            "workflow": result.get("data", {}).get("workflow"),
            "images": [image_a, image_b]  # A first, then B
        }
    }
    
    # Create combination B+A -> publish to B  
    info(f"Combine: creating B+A combination for target {target_b}")
    target_b_result = {
        "intent": "combine", 
        "data": {
            "prompt": combination_prompt,
            "refiner": "adapt",  # Use adapt refiner for combination
            "targets": [target_b],  # Publish to target B
            "workflow": result.get("data", {}).get("workflow"),
            "images": [image_b, image_a]  # B first, then A
        }
    }
    
    # Run both combinations in parallel
    threading.Thread(
        target=handle_image_generation,
        kwargs={
            "input_obj": target_a_result,
            "source": source
        }
    ).start()
    
    threading.Thread(
        target=handle_image_generation,
        kwargs={
            "input_obj": target_b_result,
            "source": source
        }
    ).start()
    
    info(f"Combine: started parallel combination threads for {target_a} and {target_b}")
    return None

def animate_workflow():
    """The catalogue's image-to-video workflow: the one, taking a single picture, whose default refiner is the animate
    refiner (h3-loop.json today: the screen clip); None if there is none."""
    from routes.utils import _load_json_once, resolve_runtime_value
    refiner = resolve_runtime_value("refiner", "animate")
    return next((w["id"] for w in _load_json_once("workflow", "workflows.json")
                 if not w.get("replaced_by") and w.get("default-refiner") == refiner
                 and w.get("uses_images", 1) == 1), None)


def async_amimate(targets, obj = {}, source="api"):
    """
    Process animation for the specified targets.
    For animation, each target needs its own image retrieved from that specific target.
    
    Args:
        targets: List of target IDs or single target ID
        obj: Optional dictionary with additional configuration
        source: Who asked, for the job tracker (alexa | scheduler | api)
        
    Returns:
        None
    """
    # Import necessary modules
    from utils.logger import info, error, warning, debug
    from routes.utils import get_image_from_target, resolve_runtime_value
    import threading
    
    result = obj
    result.setdefault("data", {}).setdefault(
        "targets",
        targets if isinstance(targets, list) else []
    )

    # Set the animation refiner
    result.setdefault("data", {})["refiner"] = resolve_runtime_value("refiner", "animate")
    
    # Handle multiple targets - each needs its own image
    if targets:
        info(f"Animate: processing {len(targets)} targets: {targets}")
        
        # Process each target separately with its own image retrieval and generation
        for target_destination in targets:
            info(f"Animate: retrieving current image from {target_destination}")
            image_payload = get_image_from_target(target_destination)
            
            # Create a separate request for each target
            # The pace the clip is played at (catalogue loop "paces"): the animator hears it, the easing renders it
            pace = (result.get("data", {}).get("pace") or "").lower() or None
            brief = result.get("data", {}).get("prompt", "") or ""
            target_result = {
                "intent": "animate",
                "data": {
                    "prompt": f"{brief} (Pace: {pace}.)" if pace and brief else brief,
                    "pace": pace,
                    "refiner": resolve_runtime_value("refiner", "animate"),
                    "targets": [target_destination],  # Single target for this request
                    # Alexa can only name the refiners' (still) workflows, so animate takes the catalogue's own
                    "workflow": animate_workflow() or result.get("data", {}).get("workflow")
                }
            }
            
            # The clip belongs to the still on the screen (routes/clips.py), and is laid onto its full-size copy
            # (routes/clip_ease.py): both are taken now, as the screen may have a new picture by the time it lands
            from routes.clips import published_still, snapshot_screen_still
            still = published_still(target_destination)
            if still:
                target_result["data"]["still"] = still
            snap = snapshot_screen_still(target_destination)
            if snap:
                target_result["data"]["still_image"] = snap

            if image_payload:
                # Include the current published image as input for animation
                target_result["data"]["images"] = [image_payload]
                info(f"Animate: found image for {target_destination}, length: {len(image_payload.get('image', ''))}")
            else:
                warning(f"Animate: no current image found for {target_destination}")
                # Continue anyway - the animator refiner can handle this case
            
            # Run the refinement + generation flow in background for this target
            threading.Thread(
                target=handle_image_generation,
                kwargs={
                    "input_obj": target_result,
                    "source": source
                }
            ).start()
    else:
        warning("Animate: no targets specified")
    
    return None

def triage_motion(image_path: str, context: str = "") -> tuple[str, str | None, bool]:
    """What should move in a picture, at what pace, and whether it loops without a rest (endless motion: fire, flowing
    water, mist), from the screens' triage reasoner (reasoners/animate_triage): (brief, pace, continuous). Asked for a
    clip, so a STILL verdict just gives no brief (the animator decides)."""
    import routes.openai
    from routes.utils import dict_substitute, build_schema_subs
    subs = build_schema_subs()
    out = routes.openai.openai_prompt(
        user_prompt=context or "No theme: a picture someone asked to see come to life.",
        system_prompt=dict_substitute("data/reasoners/animate_triage.txt.j2", subs),
        schema=json.loads(dict_substitute("data/reasoner.schema.json.j2", subs)),
        images=[image_path]) or {}
    o = out.get("outputs") or []
    if len(o) < 2 or str(o[0]).upper() != "MOVE":
        return "", None, False
    pace = str(o[3]).lower() if len(o) > 3 and str(o[3]).lower() in ("slow", "gentle", "natural") else None
    return str(o[1]), pace, len(o) > 4 and str(o[4]).strip().upper() == "LOOP"


def animate_still(bucket: str, filename: str, prompt: str = "", pace: str | None = None, space: str | None = None,
                  source: str = "api", _tries: int = 0, continuous: bool | None = None) -> dict:
    """Bring a still in a bucket to life (routes/clips.py: the clip is filed with it, linked as one object). With no
    prompt the screens' triage says what moves, at what pace and whether it loops (`continuous`: played without a rest,
    its end cross-faded into its start; with a prompt it is as asked, else a play now and then). The clip goes to the screen only if the screen is
    showing that still when it lands (routes/generate.py). Runs in the background; returns at once."""
    import base64, io, threading
    from PIL import Image, ImageOps
    from routes.bucketer import bucket_path
    path = bucket_path(bucket) / filename
    if not path.exists():
        raise FileNotFoundError(filename)
    workflow = animate_workflow()
    if not workflow:
        raise RuntimeError("no image-to-video workflow in the catalogue")

    from routes import clips_pending
    clips_pending.asked(bucket, filename, prompt, pace, space, source, _tries,   # made again if Flask restarts first
                        continuous=continuous)

    def run():
        try:
            make()
        finally:
            clips_pending.finished(bucket, filename)

    def make():
        from routes.utils import resolve_runtime_value
        brief, chosen, loops = (prompt, pace, bool(continuous)) if prompt else triage_motion(str(path))
        if continuous is not None:
            loops = bool(continuous)
        p = (pace or chosen or "").lower() or None
        im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        im.thumbnail((3840, 3840))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=92)
        data = {
            "prompt": f"{brief} (Pace: {p}.)" if p and brief else brief,
            "pace": p,
            "refiner": resolve_runtime_value("refiner", "animate"),
            "targets": [bucket],
            "workflow": workflow,
            "images": [{"name": f"{bucket}.jpg", "image": base64.b64encode(buf.getvalue()).decode()}],
            "still": filename,
            "still_image": str(path),
        }
        if loops:
            data["continuous"] = True
        if space:
            data["space"] = space
        handle_image_generation(input_obj={"intent": "animate", "data": data}, source=source)

    threading.Thread(target=run, name=f"animate-{filename[:20]}", daemon=True).start()
    return {"status": "started", "workflow": workflow}


def async_adapt(targets, obj = {}, source="api"):
    """
    Process adaptation for the specified targets.
    For adapt, each target needs its own image retrieved from that specific target.
    
    Args:
        targets: List of target IDs or single target ID
        obj: Optional dictionary with additional configuration
        source: Who asked, for the job tracker (alexa | scheduler | api)
        
    Returns:
        None
    """
    # Import necessary modules
    from utils.logger import info, error, warning, debug
    from routes.utils import get_image_from_target, resolve_runtime_value
    import threading
    
    result = obj
    result.setdefault("data", {}).setdefault(
        "targets",
        targets if isinstance(targets, list) else []
    )

    # Set the adapt refiner
    result.setdefault("data", {})["refiner"] = "adapt"
    
    # Handle multiple targets - each needs its own image
    if targets:
        info(f"Adapt: processing {len(targets)} targets: {targets}")
        
        # Process each target separately with its own image retrieval and generation
        for target_destination in targets:
            info(f"Adapt: retrieving current image from {target_destination}")
            image_payload = get_image_from_target(target_destination)
            
            # Create a separate request for each target
            target_result = {
                "intent": "adapt",
                "data": {
                    "prompt": result.get("data", {}).get("prompt", ""),
                    "refiner": "adapt",
                    "targets": [target_destination],  # Single target for this request
                    "workflow": result.get("data", {}).get("workflow"),
                    "skip-upscaling": True  # Fast adapt - skip upscale initially
                }
            }
            
            if image_payload:
                # Include the current published image as input for adaptation
                target_result["data"]["images"] = [image_payload]
                info(f"Adapt: found image for {target_destination}, length: {len(image_payload.get('image', ''))}")
            else:
                warning(f"Adapt: no current image found for {target_destination}")
                # Continue anyway - the adapt refiner can handle this case
            
            # Run the refinement + generation flow in background for this target
            threading.Thread(
                target=handle_image_generation,
                kwargs={
                    "input_obj": target_result,
                    "source": source
                }
            ).start()
            
            # Check if an auto-upscale event already exists - only throw a new one if none exists
            from routes.scheduler_utils import get_events_for_destination, throw_event
            existing_events = get_events_for_destination(target_destination)
            
            # Check if there's already an _auto_upscale event in the queue
            has_auto_upscale = any(event["key"] == "_auto_upscale" for event in existing_events["queue"])
            
            if not has_auto_upscale:
                # Throw auto-upscale event with 5s delay to ensure _user_interacting is consumed first
                throw_event(
                    scope=target_destination,
                    key="_auto_upscale",
                    delay="5s",
                    ttl="5m",
                    display_name="Auto-upscale after fast adapt",
                    payload={
                        "trigger_type": "auto_upscale",
                        "original_prompt": result.get("data", {}).get("prompt", ""),
                        "workflow": result.get("data", {}).get("workflow")
                    },
                    single_consumer=True
                )
                info(f"Adapt: Threw auto-upscale event for {target_destination} (delayed by 5s)")
            else:
                info(f"Adapt: Auto-upscale event already exists for {target_destination}, skipping")
    else:
        warning("Adapt: no targets specified")
    
    return None 