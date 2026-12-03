"""
publisher.py – one canonical place for every way we can publish an asset.

• publish_to_destination(...) – URL or local file ➜  destination (with optional bucket update)

─── New in this version ────────────────────────────────────────────────
1. Side-car handling  (media.ext.json) – created from EXIF if missing.
2. Touch() after copy so watchdogs always see fresh mtime.
3. Optional bucket append (controlled by skip_bucket parameter).
4. Generate 256×256 JPEG thumbnails for all media (first frame for videos), stored under output/thumbnails/<screen>/
"""

from __future__ import annotations

import copy, hashlib, json, shutil, subprocess, threading, time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional
import uuid
import os
import logging
import tempfile
import random
import re 
import sys

import requests
import smconfig
from utils.logger import info, error, warning, debug
from routes.utils import (
    _load_json_once, 
    detect_file_type,
    save_jpeg_with_metadata, 
    save_video_with_metadata,
    findfile,
    sidecar_path,
    ensure_sidecar_for,
    _extract_exif_json,
    _extract_mp4_comment_json,
    generate_thumbnail,
    get_image_from_target
)


from routes.bucketer import (
    _append_to_bucket,
    bucket_path,
    load_meta,
    save_meta
)


OUTPUT_ROOT = Path("output")         # centralised
ISO_NOW     = lambda: datetime.utcnow().isoformat() + "Z"

# Load publish destinations from the deployment's JSON file (deployments/<id>/publish-destinations.json)
PUBLISH_DESTINATIONS_FILE = str(smconfig.path("publish-destinations.json"))
publish_destinations = {}

def _video_frame_url(raw_url):
    """A published video's picture: same-origin, so it shows on every page that asks (the https app, a phone, the
    TVs). It was `VITE_API_URL` + path, the public IP's plain-http :5000, which an https page never loads (owner,
    24 Nov: a video published to south-screen showed a broken picture)."""
    return f"/api/generate/jpg_from_mp4?file={raw_url}"


def _same_origin(url):
    """A video picture's URL saved before _video_frame_url: its path only."""
    if isinstance(url, str) and url.startswith("http") and "/api/generate/jpg_from_mp4" in url:
        return url[url.index("/api/generate/jpg_from_mp4"):]
    return url


def _load_publish_destinations():
    """Load publish destinations from JSON file"""
    global publish_destinations
    if not publish_destinations:
        try:
            with open(PUBLISH_DESTINATIONS_FILE, 'r') as f:
                publish_destinations = json.load(f)
        except Exception as e:
            logging.error(f"Error loading publish destinations: {str(e)}")
            publish_destinations = {}



# ─────────────────────────────────────────────────────────────────────────────
# Side-car helpers
# ─────────────────────────────────────────────────────────────────────────────

# ─── Name management ─────────────────────────────
def _unique_name(original: str) -> str:
    """timestamp-uuid + same extension, e.g. 20250423-230102-abcd1234.jpg"""
    stem  = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    uid   = uuid.uuid4().hex[:8]
    return f"{stem}-{uid}{Path(original).suffix.lower()}"

# ─── Destination ─────────────────────────────────────────────────────────────
def get_destination(dest_id: str) -> dict[str, Any]:
    """Lookup a publish-destination by id (raises KeyError if unknown)."""
    _load_publish_destinations()
    for d in publish_destinations:
        if d["id"] == dest_id:
            return d
    from routes.auth.clouds import clouds  # someone's own cloud, made from the people (routes/auth/clouds.py)
    for d in clouds():
        if d["id"] == dest_id:
            return d
    raise KeyError(f"Unknown publish_destination_id '{dest_id}'")

# ─── Public wrapper ─────────────────────────────────────────────────────
def publish_to_destination(
    source: str | Path,
    publish_destination_id: str,
    metadata: dict | None = None,
    skip_bucket: bool | None = None,
    silent: bool = False,
    blank: bool = False,
    cross_bucket_mode: bool = False,
    batch_id: str | None = None,
    update_published: bool = True,
    is_history_navigation: bool = False,
    fit: str | None = None,
    transition: bool = False,
    clips: bool = True,
) -> dict:
    """
    Publish an image to a destination, optionally saving to a bucket. fit: how a still of another shape than the
    screen's is fitted to it, as the person chose when publishing (auto, crop, frame, adapt; routes/reframe.py); None
    for the screen's own setting. transition: change to it with the transition made ahead from what the screen shows
    to it, if there is one (routes/transitions.cached), else the plain cross-fade. clips: False leaves its clips
    behind (a replay of the day: one thing to look at at a time).

    Args:
        source: URL or local file path to the image
        publish_destination_id: ID of the destination to publish to
        metadata: Optional metadata to include with the image
        skip_bucket: If True, don't save to bucket. If None, determine based on source type.
        silent: If True, suppress overlay display
        blank: If True, display blank screen instead of source image
        cross_bucket_mode: If True, use cross-bucket URL format with /output/<id>.<ext>
        batch_id: Optional batch ID for the publish operation
        update_published: If False, save to bucket but don't update the published pointer

    Returns:
        dict with success status and optional error message
    """
    # Log incoming parameters
    info(f"[publish_to_destination] PARAMS: source={source}, dest={publish_destination_id}, skip_bucket={skip_bucket}")
    
    try:
        # Get destination config
        dest = get_destination(publish_destination_id)
        
        # In blank mode, publish /output/_blank.jpg to the destination (no bucket save)
        if blank:
            from routes.utils import findfile
            from PIL import Image
            blank_path = Path("output/_blank.jpg")
            if not blank_path.exists():
                # Create a simple black JPEG
                blank_path.parent.mkdir(parents=True, exist_ok=True)
                img = Image.new("RGB", (100, 100), color="black")
                img.save(blank_path, "JPEG", quality=95)
            # Publish the blank image to the destination, skip bucket
            result = _publish_to_destination(
                source=blank_path,
                publish_destination_id=publish_destination_id,
                metadata={},
                skip_bucket=True,
                silent=True,
                cross_bucket_mode=False,
                batch_id=batch_id,
                update_published=update_published,
                is_history_navigation=is_history_navigation,
                fit_screen=False,
            )
            if result["success"]:
                _update_published_info(publish_destination_id, None, None)
            return result
            
        # Determine if source is a URL or local path
        is_url = (isinstance(source, str) and 
                (source.startswith('http://') or source.startswith('https://') or source.startswith('/api/')))
        
        info(f"[publish_to_destination] Source type: {'URL' if is_url else 'Local file'}")
        
        from_sidecar = metadata is None
        # Check for metadata. If none provided, try to get it from sidecar if source is a local file
        if metadata is None and not is_url:
            # Convert string path to Path object if needed
            source_path = Path(source) if isinstance(source, str) else source
            
            # Check for sidecar file and read metadata if it exists
            from routes.utils import sidecar_path
            sidecar_file = sidecar_path(source_path)
            if sidecar_file.exists():
                try:
                    import json
                    metadata = json.loads(sidecar_file.read_text("utf-8"))
                    info(f"[publish_to_destination] Loaded metadata from sidecar: {sidecar_file}")
                except Exception as e:
                    warning(f"[publish_to_destination] Failed to read sidecar for {source_path.name}: {e}")
            
            # If still no metadata, try to extract it directly from the file
            if metadata is None:
                file_suffix = source_path.suffix.lower()
                if file_suffix in ['.jpg', '.jpeg', '.png']:
                    try:
                        metadata = _extract_exif_json(source_path)
                        if metadata:
                            info(f"[publish_to_destination] Extracted EXIF metadata from {source_path.name}")
                    except Exception as e:
                        warning(f"[publish_to_destination] Failed to extract EXIF from {source_path.name}: {e}")
                elif file_suffix in ['.mp4', '.webm', '.mov']:
                    try:
                        metadata = _extract_mp4_comment_json(source_path)
                        if metadata:
                            info(f"[publish_to_destination] Extracted metadata from video {source_path.name}")
                    except Exception as e:
                        warning(f"[publish_to_destination] Failed to extract metadata from video {source_path.name}: {e}")
            
            # Initialize metadata as empty dict if all extraction methods failed
            if metadata is None:
                metadata = {}
                info(f"[publish_to_destination] No metadata found for {source_path.name}, using empty metadata")
        
        # Default skip_bucket behavior if not specified
        if skip_bucket is None:
            # For URLs, save to bucket by default
            # For local files, only save if not already in a bucket
            skip_bucket = (not is_url) and str(source).find(f"{dest.get('file', publish_destination_id)}") >= 0
            info(f"[publish_to_destination] Determined skip_bucket={skip_bucket} automatically")

        # Default cross_bucket_mode if not specified
        if not cross_bucket_mode and not is_url:
            # Check if source is from a different bucket
            source_str = str(source) if isinstance(source, str) else str(source)
            dest_bucket_path = str(bucket_path(publish_destination_id))
            cross_bucket_mode = (not source_str.startswith(dest_bucket_path)) and '/bucket_' in source_str
            if cross_bucket_mode:
                info(f"[publish_to_destination] Detected cross-bucket publishing from source path")

        # Handle URL sources
        if is_url:
            try:
                # Handle API-relative URLs and normalize them for local server access
                if source.startswith('/api/'):
                    # This is a relative URL - rewrite it to a local file path if possible
                    info(f"[publish_to_destination] Converting API-relative URL to local path: {source}")
                    
                    # Extract bucket and filename from URL like /api/buckets/bucket_id/raw/filename
                    bucket_pattern = r'/api/buckets/([^/]+)/raw/([^/]+)'
                    match = re.match(bucket_pattern, source)
                    
                    if match:
                        bucket_id, filename = match.groups()
                        local_path = bucket_path(bucket_id) / filename
                        info(f"[publish_to_destination] Converted to local path: {local_path}")
                        
                        if local_path.exists():
                            # Use the local file directly instead of downloading
                                                    return publish_to_destination(
                            source=local_path,
                            publish_destination_id=publish_destination_id,
                            metadata=metadata or {},
                            skip_bucket=skip_bucket,
                            silent=silent,
                            cross_bucket_mode=cross_bucket_mode or True,  # URL sources are like cross-bucket
                            batch_id=batch_id,
                            update_published=update_published,
                            is_history_navigation=is_history_navigation
                        )
                
                # If source comes from a full URL that contains buckets/raw/
                # it could be an absolute URL to our own API
                bucket_pattern = r'(https?://.*?)/api/buckets/([^/]+)/raw/([^/]+)'
                match = re.match(bucket_pattern, source)
                
                if match:
                    _, bucket_id, filename = match.groups()
                    local_path = bucket_path(bucket_id) / filename
                    info(f"[publish_to_destination] Found full URL to local bucket: {local_path}")
                    
                    if local_path.exists():
                        # Use the local file directly instead of downloading
                        return publish_to_destination(
                            source=local_path,
                            publish_destination_id=publish_destination_id,
                            metadata=metadata or {},
                            skip_bucket=skip_bucket,
                            silent=silent,
                            cross_bucket_mode=cross_bucket_mode or True,  # URL sources are like cross-bucket
                            batch_id=batch_id,
                            update_published=update_published,
                            is_history_navigation=is_history_navigation
                        )

                # If we get here, we need to download the remote URL
                info(f"[publish_to_destination] Downloading remote URL: {source}")
                # connect, read: a stalled download failed nothing and held the job for ever
                response = requests.get(source, stream=True, timeout=(10, 120))
                response.raise_for_status()
                
                # --------------------------------------------------
                # Detect the correct file extension for the downloaded content
                # --------------------------------------------------
                from urllib.parse import urlparse, unquote
                parsed_url = urlparse(source)
                # Get last segment of the path (ignoring query/fragment) and unquote it
                path_tail = Path(unquote(parsed_url.path)).name  # e.g. "image.jpg"
                ext = Path(path_tail).suffix.lower()

                from routes.image_formats import STILLS, VIDEOS, CONTENT_TYPES
                file_extension = ext if ext in STILLS | VIDEOS else ''

                # Fallback: look at Content-Type header
                if not file_extension:
                    content_type = response.headers.get('Content-Type', '').lower()
                    known = next((e for t, e in CONTENT_TYPES.items() if t in content_type), None)
                    if 'video' in content_type:
                        file_extension = '.mp4'
                    elif known:
                        file_extension = known
                    else:
                        # Default safe fallback
                        file_extension = '.jpg'

                debug(f"Determined file extension: {file_extension} (url='{path_tail}', content-type='{response.headers.get('Content-Type', '')}')")
                
                # If the file is an image but not already JPEG, convert to JPEG for consistency
                image_exts = STILLS - {'.jpg'}
                is_video   = file_extension in {'.mp4', '.webm', '.mov'}

                if file_extension in image_exts and not is_video:
                    try:
                        from PIL import Image
                        from io import BytesIO

                        img = Image.open(BytesIO(response.content)).convert('RGB')
                        with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg') as temp_file:
                            img.save(temp_file, format='JPEG', quality=95, subsampling=0)
                            temp_path = Path(temp_file.name)
                        debug(f"Image converted to JPEG for publishing (original ext {file_extension}) -> {temp_path.name}")
                        file_extension = '.jpg'  # normalise
                    except Exception as e:
                        warning(f"JPEG conversion failed ({file_extension}), falling back to original content: {e}")
                        with tempfile.NamedTemporaryFile(delete=False, suffix=file_extension) as temp_file:
                            temp_file.write(response.content)
                            temp_path = Path(temp_file.name)
                else:
                    # Create a temporary file with determined extension (video or already jpg)
                    with tempfile.NamedTemporaryFile(delete=False, suffix=file_extension) as temp_file:
                        temp_file.write(response.content)
                        temp_path = Path(temp_file.name)
                
                # Publish the downloaded file
                result = _publish_to_destination(
                    source=temp_path,
                    publish_destination_id=publish_destination_id,
                    metadata=metadata or {},
                    skip_bucket=skip_bucket,
                    silent=silent,
                    cross_bucket_mode=cross_bucket_mode or True,  # URL sources are like cross-bucket
                    batch_id=batch_id,
                    update_published=update_published,
                    is_history_navigation=is_history_navigation,
                    fit=fit,
                )
                
                # Clean up the temporary file
                temp_path.unlink()
                
                return result
                
            except Exception as e:
                return {"success": False, "error": f"Failed to download image: {str(e)}"}

        # Handle local file sources
        try:
            # Convert source to Path if it's a string
            source_path = Path(source) if isinstance(source, str) else source
            metadata = _with_origin_and_transition(source_path, publish_destination_id, dest, metadata or {},
                                                   from_sidecar, transition and update_published)

            # Publish the local file
            result = _publish_to_destination(
                source=source_path,
                publish_destination_id=publish_destination_id,
                metadata=metadata or {},
                skip_bucket=skip_bucket,
                silent=silent,
                cross_bucket_mode=cross_bucket_mode,
                batch_id=batch_id,
                update_published=update_published,
                is_history_navigation=is_history_navigation,
                fit=fit,
            )
            placing = (result.get("meta") or {}).pop("placing", None)
            # the change's transition, for a scheduler wait that is as long as the change (_change_s): it went up in
            # the screen state but not in the result, so the day's replay waited the cross-fade's 8 s and cut each
            # 15 s transition short (owner, 1 Dec: "jumps the last 2-3s of each transition")
            if result.get("success") and metadata.get("transition"):
                result.setdefault("meta", {})["transition"] = metadata["transition"]
            if result.get("success") and update_published and clips:
                _publish_clip_of(source_path, publish_destination_id, result, placing, batch_id, is_history_navigation,
                                 skip_bucket, cross_bucket_mode)
            
            return result
            
        except Exception as e:
            return {"success": False, "error": f"Failed to publish image: {str(e)}"}
    except Exception as e:
        error(f"Publish failed: {e}")
        return {"success": False, "error": str(e)}

def _with_origin_and_transition(source: Path, dest_id: str, dest: dict, metadata: dict, from_sidecar: bool,
                                transition: bool) -> dict:
    """The metadata a local picture goes up with: its origin ("bucket/name") kept on every copy, so a copy finds the
    transitions made for the original; a `transition` left in its sidecar by an earlier change dropped; and, asked
    for, the one made ahead from what the screen shows to it (routes/transitions.py)."""
    try:
        root = Path(bucket_path(dest_id)).parent.resolve()
        if not metadata.get("origin") and source.resolve().parent.parent == root and (source.parent / "bucket.json").exists():
            metadata = {**metadata, "origin": f"{source.parent.name}/{source.name}"}
        if from_sidecar and "transition" in metadata:
            metadata = {k: v for k, v in metadata.items() if k != "transition"}
        if transition and not dest.get("headless") and source.suffix.lower() not in {".mp4", ".webm", ".mov"}:
            from routes.transitions import cached
            t = cached(dest_id, source, metadata)
            if t:
                info(f"[publish] {dest_id}: changing with the transition {t.get('file')} ({t.get('idea')})")
                metadata = {**metadata, "transition": t}
    except Exception as e:
        warning(f"[publish] {dest_id}: no transition looked up ({e})")
    return metadata


def _publish_clip_of(still: Path, publish_destination_id: str, result: dict, placing: str | None, batch_id,
                     is_history_navigation: bool, skip_bucket, cross_bucket_mode: bool) -> None:
    """A published still brings its newest clip with it (routes/clips.py): the clip goes up after the picture (after
    it lands, when it is still being fitted to the screen), so the screen shows the picture and then it comes to
    life. A copy into another bucket is linked to the still's copy."""
    from routes.image_formats import STILLS
    from routes.clips import clips_of
    if still.suffix.lower() not in STILLS or not still.parent.is_dir():
        return
    try:
        clips = clips_of(still.parent, still.name)
    except Exception as e:
        warning(f"[publish] could not look for {still.name}'s clips: {e}")
        return
    if not clips:
        return
    clip = clips[0]
    meta = {}
    try:
        meta = json.loads(sidecar_path(clip).read_text("utf-8"))
    except Exception:
        pass
    meta["still"] = (result.get("meta") or {}).get("filename") or still.name
    info(f"[publish] {still.name} has a clip: publishing {clip.name} after it")

    def go():
        # into the destination's bucket exactly when the still went there (then linked to the still's copy)
        res = publish_to_destination(source=clip, publish_destination_id=publish_destination_id, metadata=meta,
                                     skip_bucket=skip_bucket, cross_bucket_mode=cross_bucket_mode, silent=True,
                                     batch_id=batch_id, is_history_navigation=is_history_navigation)
        if not res.get("success"):
            warning(f"[publish] {still.name}'s clip did not go up: {res.get('error')}")
    if not _when_placed(placing, go):
        go()


# ─── overlay helper ────────────────────────────────────────────────────────
def _send_overlay_prompt(screen_id: str, metadata: dict[str, Any], base: str | None = None) -> None:
    """
    Fire an overlay to the given screen with whatever fields we can find
    in the metadata dict.  Missing keys are simply rendered blank.
    """
    from routes.display import send_overlay           # late import = no circular deps
    dest = get_destination(screen_id)                 # already cached by _load_json_once

    substitutions = {
        # what was drawn (the refiner's prompt) when there is one, as the picture's info shows (owner, 1 Dec)
        "PROMPT_TEXT"   : metadata.get("final_prompt") or metadata.get("refined_prompt") or metadata.get("prompt", ""),
        "WORKFLOW_TEXT" : metadata.get("workflow", ""),
        "SEED"          : metadata.get("seed", ""),
        "GENERATION_TIME_SECONDS": metadata.get("generation_time_seconds", ""),
        "GENERATION_COST_GBP": metadata.get("generation_cost_gbp", ""),
        "DURATION"      : 30,
        "WHEN_GENERATED": metadata.get("when_generated", ""),
        "TIME_TO_GENERATE": metadata.get("time_to_generate", ""),
    }

    send_overlay(
        html="overlay_prompt.html.j2",
        screens=[screen_id],
        substitutions=substitutions,
        duration=30_000,        # 30 s
        clear=True,
        fadein=1200,            # eases in after the picture
        with_base=True,         # the TV holds it until the picture has cross-faded in
        base=base,              # ... that picture: the screen state's still url
    )
    
# ─────────────────────────────────────────────────────────────────────────────
# Internal helper – bucket append
# ─────────────────────────────────────────────────────────────────────────────
def _published_sidecar(source_sidecar: Path, source_metadata: dict | None) -> dict:
    """The screen's published sidecar: the picture's own, with the origin this publish found for it and the
    transition to play now (none left from an earlier change)."""
    data = json.loads(source_sidecar.read_text("utf-8"))
    extra = source_metadata or {}
    if extra.get("origin") and not data.get("origin"):
        data["origin"] = extra["origin"]
    if extra.get("transition"):
        data["transition"] = extra["transition"]
    else:
        data.pop("transition", None)
    return data


def _record_publish(bucket: str, filename: str, when: str, source_metadata: dict = None, cross_bucket_mode: bool = False, file_extension: str = None, is_history_navigation: bool = False) -> None:
    """
    Persist publish information in multiple locations to maintain consistency:
    1. Update the bucket's bucket.json with published_meta
    2. Create/update the published info in a separate file at /output/<id>.<ext>.json
    3. Record in history stack if this is a new publish (not undo/redo)
    
    Args:
        bucket: The bucket ID
        filename: The published file name 
        when: ISO timestamp of when the publish happened
        source_metadata: Complete metadata for the published file
        cross_bucket_mode: If True, use cross-bucket URL format with /output/<id>.<ext>
        file_extension: Explicit file extension to use (including the dot, e.g. '.mp4')
        is_history_navigation: True if this is an undo/redo operation, False for new publishes
    """
    # Determine the extension to use for building URLs
    extension = ".jpg"  # Default
    bucket_dir = bucket_path(bucket)
    file_path = bucket_dir / filename if filename else None
    
    # Log information to help debug extension detection
    info(f"Publishing: bucket={bucket}, filename={filename}, cross_bucket_mode={cross_bucket_mode}, explicit_extension={file_extension}")
    
    if file_extension is not None:
        # Use explicit extension if provided
        extension = file_extension
    
    info(f"Final extension determined: {extension}")
    
    if not cross_bucket_mode:
        raw_url = f"/output/{bucket}/{filename}"
        thumbnail_url = f"/output/{bucket}/thumbnails/{filename}.jpg"  # thumbnails are <file>.jpg
    else:
        raw_url = f"/output/{bucket}{extension}"
        
        if extension.lower() in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
            thumbnail_url = raw_url
        elif extension.lower() in ['.mp4', '.webm', '.mov']:
            thumbnail_url = _video_frame_url(raw_url)
        else:
            thumbnail_url = "/static/placeholder.jpg"
    
    info(f"Generated URLs: raw_url={raw_url}, thumbnail_url={thumbnail_url}")
    
    # Handle history tracking
    if not is_history_navigation:
        # This is a new publish - record in history stack
        from routes.publish_utils import record_new_publish
        try:
            history_result = record_new_publish(
                destination_id=bucket,
                filename=filename,
                published_at=when,
                raw_url=raw_url,
                thumbnail_url=thumbnail_url,
                metadata=source_metadata
            )
            info(f"[history] Recorded new publish in history: {history_result.get('success', False)}")
        except Exception as e:
            warning(f"[history] Failed to record new publish in history: {e}")
    
    # Always update the legacy published_meta for backward compatibility
    meta = load_meta(bucket)
    
    # Merge with existing published_meta instead of overwriting
    if "published_meta" not in meta:
        meta["published_meta"] = {}
    
    # Update the current published image info without destroying history
    meta["published_meta"]["filename"] = filename
    meta["published_meta"]["published_at"] = when
    meta["published_meta"]["raw_url"] = raw_url
    meta["published_meta"]["thumbnail_url"] = thumbnail_url
    
    if source_metadata:
        meta["published_meta"]["metadata"] = source_metadata
    
    # When this is history navigation, don't touch the history fields
    # (they were already updated by the history manager)
    if not is_history_navigation:
        # This is a regular publish, so the history fields should be updated by record_new_publish above
        pass
        
    save_meta(bucket, meta)
    
    base_output_dir = Path(bucket_dir).parent
    published_info_path = base_output_dir / f"{bucket}{extension}.json"
    
    if file_path and file_path.exists():
        source_sidecar = sidecar_path(file_path)
        
        if source_sidecar.exists():
            try:
                # the picture's sidecar, with what this publish adds (_with_origin_and_transition): its origin, and
                # the transition to play now, never one left from an earlier change
                _write_json_atomically(published_info_path, _published_sidecar(source_sidecar, source_metadata))
                info(f"Copied sidecar from {source_sidecar} to {published_info_path}")
                return
            except Exception as e:
                warning(f"Failed to copy sidecar: {e}")
                try:
                    _copy_atomically(source_sidecar, published_info_path)
                    return
                except Exception:
                    pass
    
    if source_metadata:
        try:
            _write_json_atomically(published_info_path, source_metadata)
            info(f"Created published sidecar with provided metadata at {published_info_path}")
            return
        except Exception as e:
            warning(f"Failed to write metadata to published sidecar: {e}")
    
    target_file = base_output_dir / f"{bucket}{extension}"
    if os.path.exists(target_file):
        try:
            ensure_sidecar_for(target_file)
            created_sidecar = sidecar_path(target_file)
            if created_sidecar.exists() and created_sidecar != published_info_path:
                shutil.move(created_sidecar, published_info_path)
            info(f"Created published sidecar using ensure_sidecar_for at {published_info_path}")
        except Exception as e:
            error(f"Failed to create sidecar using ensure_sidecar_for: {e}")
            try:
                minimal_meta = {
                    "type": "image" if extension.lower() in [".jpg", ".jpeg", ".png"] else "video",
                    "published_at": when
                }
                _write_json_atomically(published_info_path, minimal_meta)
                info(f"Created minimal fallback sidecar at {published_info_path}")
            except Exception as e2:
                error(f"Failed even to create minimal fallback sidecar: {e2}")

from routes.image_formats import STILLS as _STILLS, VIDEOS as _VIDEOS
_TEMP_MEDIA_EXTS = _STILLS | _VIDEOS

def _place_atomically(src: Path, dst: Path) -> None:
    """Copy ``src`` to ``dst`` in one step (a hidden temp file in the same folder, then os.replace), with the mtime set
    to now as before. A reader (the TV page, room's live art feed) never sees a half-written file: at 06:37 on 23 Oct
    the live art feed hit "moov atom not found" mid-copy."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = _tmp_beside(dst)
    try:
        shutil.copy2(src, tmp)
        tmp.touch()
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)


# The screen's own file (output/<screen>.<ext>) is read by the TV page and by room_service's live art feed, and both
# look only for <screen>.jpg, .JPG and .mp4. A still in any other format is therefore placed as a JPEG: on 17 Nov a PNG
# from the new worker was published as north-screen.png, the job said done and the TV kept the old picture.
SCREEN_STILL_EXT = ".jpg"
_STILLS_TO_JPEG = _STILLS - {".jpg"}


def screen_file_extension(source_ext: str | None) -> str | None:
    """The extension a published file gets as the screen's own file: .jpg for every still, else as it is."""
    if source_ext and source_ext.lower() in _STILLS_TO_JPEG | {".jpg"}:
        return SCREEN_STILL_EXT
    return source_ext


# Placing a screen's file and the extended-copy swap's check-then-place happen one at a time
_PLACE_LOCK = threading.RLock()
# The publish each screen file should show: a reframe that finishes after a newer publish is not placed
_LATEST: dict[str, str] = {}
# What waits for a picture that is still being reframed to reach the screen (its prompt overlay): token -> callables
_WHEN_PLACED: dict[str, list] = {}


def _when_placed(token: str | None, then) -> bool:
    """Run ``then`` once the picture being reframed under ``token`` is on the screen (never, if the screen is given
    something newer first). False: nothing is being made under that token, so the caller does it now."""
    with _PLACE_LOCK:
        if token in _WHEN_PLACED:
            _WHEN_PLACED[token].append(then)
            return True
    return False


def _place_for_screen(src: Path, dst: Path, dest: dict | None = None, metadata: dict | None = None,
                      fit: str | None = None) -> str | None:
    """Place ``src`` as the screen's file ``dst`` in one step. With the screen's ``dest``, a still of another shape
    than the screen's is fitted as the person chose (fit) or else as the screen's setting says (routes/reframe.py):
    cropped where the subject is before it goes up; or (auto: the AI's plan; adapt: extended) made in the background
    while the screen keeps its picture, then placed, so the screen changes once (owner, 19 Nov: devtest flicked between
    a barred portrait and its widened copy as four pictures were made in a row); or whole (frame).

    Returns None when the picture is on the screen, or a token (for _when_placed) while it is still being made."""
    plan = _reframe_plan(src, dest, metadata, fit) if dest else None
    eased = None if plan else _ease_plan(src)
    token = uuid.uuid4().hex
    making = bool(plan and not plan["ready"]) or bool(eased and not eased["ready"])
    with _PLACE_LOCK:
        _LATEST[str(dst)] = token
        if making:
            _WHEN_PLACED[token] = []
        else:
            _place_file(plan["ready"] if plan else eased["ready"] if eased else src, dst)
    if not making:
        return None
    if plan:
        threading.Thread(target=_extend_for_screen, args=(plan, dst, token), name=f"extend-{dst.stem}",
                         daemon=True).start()
    else:
        threading.Thread(target=_ease_for_screen, args=(eased, dst, token), name=f"ease-{dst.stem}",
                         daemon=True).start()
    return token


# A video without its ease rendered in gets it for the screen (routes/clip_ease.py ease_video): the browser's own ease
# stepped at the start, stopped short and ended abruptly (owner, 20 Nov). Kept by the video's name, size and time, so a
# republish places it at once.
def _ease_plan(src: Path) -> dict | None:
    """{"src", "cache", "ready": the eased copy when it is already made} for a video that needs one, else None."""
    if src.suffix.lower() != ".mp4":
        return None
    from routes.clip_ease import clip_tag
    if (clip_tag(src) or {}).get("eased"):
        return None
    st = src.stat()
    key = hashlib.sha1(f"{src.resolve()}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:20]
    from routes.bucketer import BASE_OUTPUT
    cache = Path(BASE_OUTPUT) / "_eased" / f"{key}.mp4"
    return {"src": src, "cache": cache, "ready": cache if cache.exists() else None}


def _ease_for_screen(plan: dict, dst: Path, token: str) -> None:
    """Make the eased copy (in its own process, at low priority: seconds of numpy and x264) and put it on the screen
    unless the screen has been given something newer since. If it can't be made, the video goes up as it is."""
    cache = plan["cache"]
    made = None
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache.with_name(f".{cache.name}.tmp.mp4")
        run = subprocess.run(["nice", "-n", "10", sys.executable, "-m", "routes.clip_ease", "--video", str(plan["src"]),
                              str(tmp)], capture_output=True, text=True, timeout=900,
                             cwd=str(Path(__file__).resolve().parent.parent))
        if run.returncode != 0:
            raise RuntimeError(run.stderr.strip()[-300:])
        os.replace(tmp, cache)
        made = cache
        for old in cache.parent.glob("*.mp4"):          # a week's worth is plenty
            if old.stat().st_mtime < time.time() - 7 * 86400:
                old.unlink(missing_ok=True)
    except Exception as e:
        warning(f"[publish] easing {plan['src'].name} for the screen failed, so it goes up as it is: {e}")
    with _PLACE_LOCK:
        waiting = _WHEN_PLACED.pop(token, [])
        if _LATEST.get(str(dst)) != token:
            info(f"[publish] {dst.stem} was given something newer while its video was eased")
            return
        _place_file(made or plan["src"], dst)
    info(f"[publish] {dst.stem} now shows {plan['src'].name}" + (" with its ease" if made else ""))
    for then in waiting:
        try:
            then()
        except Exception as e:
            warning(f"[publish] after placing the video on {dst.stem}: {e}")


def _reframe_plan(src: Path, dest: dict, metadata: dict | None, fit: str | None = None) -> dict | None:
    """What to do with a still of another shape than the screen's: {"mode", "size", "cache", "ready": a file to place
    now or None (auto, adapt: made in the background)}. None: place it as it is (frame, a picture of the screen's
    shape, a video, or, unless the person chose, a picture whose shape was chosen at the generator)."""
    from PIL import Image, ImageOps
    from routes import reframe
    if src.suffix.lower() not in _STILLS_TO_JPEG | {".jpg"} or not (dest.get("maxwidth") and dest.get("maxheight")):
        return None
    chosen = reframe.mode_of(fit)
    mode = chosen or reframe.mode_of(reframe.screen_policy(dest["id"])) or "frame"
    if mode == "frame":
        return None
    if chosen:
        metadata = {}
    elif metadata is None and sidecar_path(src).exists():
        try:
            metadata = json.loads(sidecar_path(src).read_text(encoding="utf-8"))
        except Exception:
            metadata = None
    if (metadata or {}).get("shape") in reframe.SHAPES:
        return None
    size = (int(dest["maxwidth"]), int(dest["maxheight"]))
    try:
        with Image.open(src) as img:
            picture = ImageOps.exif_transpose(img).convert("RGB")
    except Exception as e:
        warning(f"[publish] could not read {src.name} to fit it to {dest['id']}: {e}")
        return None
    if not reframe.off_shape(picture.size, size[0] / size[1]):
        return None
    plan = {"mode": mode, "size": size, "cache": reframe.cache_path(src, size, mode), "picture": picture,
            "screen": dest["id"], "name": dest.get("name") or dest["id"], "ready": None}
    if plan["cache"].exists():
        plan["ready"] = plan["cache"]
    elif mode == "crop":
        plan["ready"] = reframe.save_cached(reframe.ai_crop(picture, size[0] / size[1]), plan["cache"])
    info(f"[publish] {src.name} {picture.width}x{picture.height} on {dest['id']} {size[0]}x{size[1]}: {mode}"
         + (" (ready)" if plan["ready"] else " (in the background)"))
    return plan


def _extend_for_screen(plan: dict, dst: Path, token: str) -> None:
    """Make the reframed copy (auto: the AI's plan; adapt: extended), keep it, and put it on the screen unless the
    screen has been given something newer since. If it can't be made, the picture goes up whole."""
    from routes import reframe
    size = plan["size"]
    make = reframe.auto if plan["mode"] == "auto" else reframe.extend
    try:
        extended = make(plan["picture"], size[0] / size[1], size, target=plan["screen"],
                        label=f"Fit the picture to {plan['name']}" + (" (auto)" if plan["mode"] == "auto" else ""))
        reframe.save_cached(extended, plan["cache"])
        made = plan["cache"]
    except Exception as e:
        warning(f"[publish] reframing a picture for {plan['screen']} failed, so it goes up whole: {e}")
        made = None
    with _PLACE_LOCK:
        waiting = _WHEN_PLACED.pop(token, [])
        if _LATEST.get(str(dst)) != token:
            info(f"[publish] {plan['screen']} was given something newer while this picture was reframed"
                 + ("; the copy is kept for next time" if made else ""))
            return
        if made:
            _place_file(made, dst)
        else:
            _place_image(plan["picture"], dst)
    info(f"[publish] {plan['screen']} now shows the {'reframed' if made else 'whole'} picture")
    for then in waiting:
        try:
            then()
        except Exception as e:
            warning(f"[publish] after placing the picture on {plan['screen']}: {e}")


def _place_image(img, dst: Path) -> None:
    """A picture in memory as the screen's file, in one step."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = _tmp_beside(dst)
    try:
        img.convert("RGB").save(tmp, format="JPEG", quality=95, subsampling=0)
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)


def _place_file(src: Path, dst: Path) -> None:
    """Place ``src`` as the screen's file ``dst`` in one step: a still that is not a JPEG, or a JPEG stored on its side
    with an EXIF rotate tag (a phone's photo; the live art feed and anything else that reads pixels ignores the tag), is
    converted upright (q95, 4:4:4); anything else is copied as _place_atomically does."""
    if src.suffix.lower() not in _STILLS_TO_JPEG - {".jpeg"} and not _rotated(src):
        _place_atomically(src, dst)
        return
    from PIL import Image, ImageOps
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = _tmp_beside(dst)
    try:
        with Image.open(src) as img:
            ImageOps.exif_transpose(img).convert("RGB").save(tmp, format="JPEG", quality=95, subsampling=0)
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)


def _rotated(src: Path) -> bool:
    """A JPEG whose EXIF says to turn or mirror it to show it upright."""
    if src.suffix.lower() not in (".jpg", ".jpeg"):
        return False
    from PIL import Image
    try:
        with Image.open(src) as img:
            return img.getexif().get(0x0112, 1) not in (0, 1)
    except Exception:
        return False


def _tmp_beside(dst: Path) -> Path:
    """A hidden temp name next to ``dst`` (same filesystem, so os.replace is one step), unique per process and thread:
    two web threads publishing to the same screen at once must not share one."""
    return dst.with_name(f".{dst.name}.{os.getpid()}.{threading.get_ident()}.tmp")


def _copy_atomically(src: Path, dst: Path) -> None:
    """shutil.copy2 (mtime kept), but readers of the published sidecar never see it half-written."""
    tmp = _tmp_beside(dst)
    try:
        shutil.copy2(src, tmp)
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)


def _write_json_atomically(dst: Path, data) -> None:
    """The published sidecar's json.dump, written in one step."""
    tmp = _tmp_beside(dst)
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, indent=2, sort_keys=True, ensure_ascii=False, fp=f)
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)


# Video art is re-encoded once it is placed, so a still at any moment of it is quick: room_service grabs a frame for the
# matched cut between art and live, and a clip with keyframes 10 s apart and its index at the end took 10-12 s to grab
# on a busy PC (23 Oct, south). One keyframe a second and the index first make that well under 2 s.
_REENCODE_LOCK = threading.Lock()
KEYFRAME_MAX_GAP_S = 1.1


def _keyframes_dense(path: Path) -> tuple[bool, float]:
    """(already dense enough to skip, the video's fps) from ffprobe: keyframes at most KEYFRAME_MAX_GAP_S apart and
    the moov index before the media data."""
    fps = 24.0
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate",
                              "-of", "csv=p=0", str(path)], capture_output=True, text=True, timeout=30).stdout.strip()
        num, _, den = out.partition("/")
        fps = float(num) / float(den or 1) if num else fps
        keys = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-skip_frame", "nokey",
                               "-show_entries", "frame=pts_time", "-of", "csv=p=0", str(path)],
                              capture_output=True, text=True, timeout=60).stdout.split()
        ts = sorted(float(k.strip(",")) for k in keys if k.strip(","))
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                    str(path)], capture_output=True, text=True, timeout=30).stdout.strip() or 0)
        gaps = [b - a for a, b in zip(ts, ts[1:] + [dur])]
        with open(path, "rb") as fh:
            head = fh.read(64 * 1024)
        moov_first = head.find(b"moov") != -1 and (head.find(b"mdat") == -1 or head.find(b"moov") < head.find(b"mdat"))
        return bool(ts) and max(gaps or [0]) <= KEYFRAME_MAX_GAP_S and moov_first, fps
    except Exception as e:                          # noqa: BLE001 - can't tell: re-encode
        warning(f"publish: ffprobe of {path.name} failed ({e}); re-encoding it")
        return False, fps


def _reencode_video_art(dst: Path) -> None:
    """Re-encode the placed clip ``dst`` (x264, a keyframe every second, index first; audio copied) at idle CPU
    priority, and swap it in only if ``dst`` is still the file placed (a newer publish wins). The mtime is kept, so the
    page's cache-busting ``?t=`` doesn't reload the same picture. A worker thread; never raises."""
    try:
        st = dst.stat()
    except OSError:
        return
    placed = (st.st_size, st.st_mtime_ns)
    tmp = dst.with_name(f".{dst.name}.{os.getpid()}.reencode.tmp")
    with _REENCODE_LOCK:                            # one at a time: a burst of publishes never stacks encodes
        try:
            dense, fps = _keyframes_dense(dst)
            if dense:
                debug(f"publish: {dst.name} already has a keyframe a second and its index first")
                return
            g = str(max(1, round(fps)))
            cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(dst),
                   "-map", "0:v:0", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
                   "-g", g, "-keyint_min", g, "-sc_threshold", "0", "-pix_fmt", "yuv420p", "-c:a", "copy",
                   "-movflags", "+faststart", "-f", "mp4", str(tmp)]
            if shutil.which("chrt"):
                cmd = ["chrt", "-i", "0"] + cmd     # SCHED_IDLE: nice 19 isn't enough under WSL
            t0 = datetime.utcnow()
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
            if r.returncode != 0 or not tmp.exists():
                warning(f"publish: re-encode of {dst.name} failed (rc {r.returncode}): {r.stderr[-300:].strip()}")
                return
            try:
                now = dst.stat()
            except OSError:
                return
            if (now.st_size, now.st_mtime_ns) != placed:
                info(f"publish: {dst.name} was replaced while it re-encoded; keeping the newer file")
                return
            os.replace(tmp, dst)
            os.utime(dst, ns=(now.st_atime_ns, placed[1]))
            info(f"publish: {dst.name} re-encoded for quick stills (a keyframe every {g} frames, index first) in "
                 f"{(datetime.utcnow() - t0).total_seconds():.0f} s")
        except Exception as e:                      # noqa: BLE001
            warning(f"publish: re-encode of {dst.name} failed: {e}")
        finally:
            tmp.unlink(missing_ok=True)


def _after_placing(dst: Path) -> None:
    """Video art goes to the re-encoder in the background; anything else needs nothing."""
    if dst.suffix.lower() in (".mp4", ".m4v", ".mov"):
        threading.Thread(target=_reencode_video_art, args=(dst,), name=f"reencode-{dst.stem}", daemon=True).start()


def _source_within_allowed_roots(source, output_root) -> bool:
    """Local publish sources must be media-store files or our own temp media
    files (URL downloads, uploads). Anything else would be copied into the
    publicly served output tree, e.g. a request naming ../../.env."""
    try:
        real = os.path.realpath(str(source))
    except Exception:
        return False

    def _within(root) -> bool:
        real_root = os.path.realpath(str(root))
        return os.path.commonpath([real, real_root]) == real_root

    if _within(output_root):
        return True
    # Our own downloads are NamedTemporaryFiles directly in the temp dir
    return (os.path.dirname(real) == os.path.realpath(tempfile.gettempdir())
            and Path(real).suffix.lower() in _TEMP_MEDIA_EXTS)


def _publish_to_destination(
    source: Path,
    publish_destination_id: str,
    metadata: dict,
    skip_bucket: bool,
    silent: bool,
    cross_bucket_mode: bool = False,
    batch_id: str | None = None,
    update_published: bool = True,
    is_history_navigation: bool = False,
    fit_screen: bool = True,
    fit: str | None = None,
) -> dict:
    """Internal helper for publish_to_destination. fit_screen: a still of another shape than the screen's goes up
    as the screen's Settings choice says (_place_for_screen); False for the blank screen."""
    try:
        # Raises for unknown ids, so the root below comes from a configured id
        dest = get_destination(publish_destination_id)

        if not _source_within_allowed_roots(source, Path(bucket_path(publish_destination_id)).parent):
            warning(f"[publish] Refusing source outside media store/temp dir: {source}")
            return {"success": False, "error": "Source path is not allowed"}

        if dest.get("headless", False):
            bucket_filename = None
            if not skip_bucket:
                bucket_file_path = _append_to_bucket(
                    publish_destination_id,
                    source,
                    batch_id=batch_id,
                    metadata=metadata,
                )
                bucket_filename = bucket_file_path.name
            return {
                "success": True,
                "meta": {
                    "filename": bucket_filename or source.name,
                    "published_at": datetime.utcnow().isoformat() + "Z",
                    "headless": True
                }
            }

        source_filepath = source
        bucket_filename = None
        making = None     # a token while the picture is still being fitted to the screen (_place_for_screen)
        
        if not skip_bucket:
            bucket_file_path = _append_to_bucket(
                publish_destination_id,
                source,
                batch_id=batch_id,
                metadata=metadata,
            )
            source_filepath = bucket_file_path
            bucket_filename = bucket_file_path.name
        else:
            source_str = str(source)
            bucket_dir_str = str(bucket_path(publish_destination_id))
            is_from_same_bucket = source_str.startswith(bucket_dir_str)
            
            if is_from_same_bucket:
                bucket_filename = source.name
                info(f"Source is from same bucket, using filename: {bucket_filename}")

        file_extension = source_filepath.suffix if isinstance(source_filepath, Path) else None
        
        if (not file_extension or file_extension == "") and metadata and metadata.get("type", "").lower() == "video":
            file_extension = ".mp4" 
            info(f"Using .mp4 extension based on video metadata type")
        
        info(f"Detected file extension for publishing: {file_extension}")
        # The screen's own file is always <screen>.jpg or .mp4 (see _place_for_screen)
        screen_extension = screen_file_extension(file_extension)
            
        base_output_dir = Path(bucket_path(publish_destination_id)).parent
        
        if cross_bucket_mode:
            display_path = base_output_dir / f"{dest['id']}{screen_extension}"
        else:
            display_path = source_filepath
            
            debug(f"Same-bucket publishing - source file is already in place at {display_path}")
            
            # Only copy to direct output path if we're updating the published pointer
            if update_published:
                direct_output_path = base_output_dir / f"{dest['id']}{screen_extension}"
                debug(f"Same-bucket publishing - also copying to direct output path: {direct_output_path}")
                
                try:
                    making = _place_for_screen(source_filepath, direct_output_path, dest if fit_screen else None, metadata, fit) or making
                    _after_placing(direct_output_path)
                except Exception as e:
                    error(f"Failed to copy to direct output path: {e}")
        
        # Only copy to display path if we're updating the published pointer
        if update_published and source_filepath != display_path:
            making = _place_for_screen(source_filepath, display_path, dest if fit_screen else None, metadata, fit) or making
            _after_placing(display_path)

        effective_metadata = None
        
        if metadata:
            effective_metadata = metadata
            debug(f"Using explicitly provided metadata for publishing")
            
        elif source_filepath.exists():
            source_sidecar = sidecar_path(source_filepath)
            if source_sidecar.exists():
                try:
                    with open(source_sidecar, 'r', encoding='utf-8') as f:
                        effective_metadata = json.load(f)
                        debug(f"Using metadata from source sidecar: {source_sidecar}")
                except Exception as e:
                    warning(f"Failed to read metadata from source sidecar: {e}")
                    
        publish_time = datetime.utcnow().isoformat() + "Z"
        
        # Only update the published pointer if requested
        if update_published:
            # CRITICAL FIX: For same-bucket publishing, cross_bucket_mode should ALWAYS be False
            # to ensure immutable bucket URLs are generated correctly
            actual_cross_bucket_mode = cross_bucket_mode and (source_filepath != display_path)
            
            _record_publish(
                bucket=publish_destination_id,
                filename=bucket_filename or source_filepath.name, 
                when=publish_time,
                source_metadata=effective_metadata,
                cross_bucket_mode=actual_cross_bucket_mode,
                file_extension=screen_extension,
                is_history_navigation=is_history_navigation
            )

            # the prompt overlay goes up with the picture: at once, or when a picture still being fitted to the
            # screen lands (owner, 19 Nov: "it showed the overlay immediately but didn't then upload photo until a
            # minute later ... overlay only when the image landed")
            # what the screen shows, as one document, once its file has landed (routes/screen_state.py); its caption
            # goes with it, naming the still it belongs to
            def write_state():
                from routes import screen_state
                # the bucket copy's name too: a still's clip names its still by it (_publish_clip_of)
                st = screen_state.placed(dest["id"], base_output_dir / f"{dest['id']}{screen_extension}",
                                         {**(effective_metadata or {}), "filename": bucket_filename or source_filepath.name})
                if not silent and effective_metadata:
                    _send_overlay_prompt(publish_destination_id, effective_metadata,
                                         base=((st or {}).get("still") or {}).get("url"))
            if not _when_placed(making, write_state):
                write_state()

        meta = {"filename": bucket_filename or source_filepath.name, "published_at": publish_time}
        if making:
            meta["fitting"] = dest.get("name") or dest["id"]   # still being fitted: it goes up when it is made
            meta["placing"] = making                           # for what must follow it (its clip); taken off again
        return {"success": True, "meta": meta}
    except Exception as e:
        error(f"Publish failed: {e}")
        return {"success": False, "error": str(e)}

_published_meta_cache: dict = {}      # bucket.json path -> ((mtime_ns, size), the fields of its published_meta read here)
_PUBLISHED_FIELDS = ("filename", "published_at", "raw_url", "thumbnail_url", "metadata")


def _bucket_published_meta(path: str):
    """A bucket.json's published_meta (the fields get_published_info reads; not its history), parsed again only when
    the file changes: the scheduler asks on every template, and the-beast's bucket.json is 1.5 MB (25 ms of GIL a read,
    room_service's loop starved, 29 Nov)."""
    st = os.stat(path)
    key = (st.st_mtime_ns, st.st_size)
    hit = _published_meta_cache.get(path)
    if hit is None or hit[0] != key:
        with open(path, 'r') as f:
            pm = json.load(f).get("published_meta")
        hit = (key, {k: pm[k] for k in _PUBLISHED_FIELDS if k in pm} if isinstance(pm, dict) else pm)
        _published_meta_cache[path] = hit
    return copy.deepcopy(hit[1])


def get_published_info(publish_destination_id: str) -> dict:
    """
    Get information about the currently published image for a destination.
    This function is for internal use by other modules.
    
    Args:
        publish_destination_id: ID of the destination to check
        
    Returns:
        Dictionary with published info or empty dict if not found
    """
    debug(f"get_published_info called for destination: {publish_destination_id}")
    try:
        dest = get_destination(publish_destination_id)
        
        from routes.bucketer import meta_path
        bucket_meta_path = meta_path(publish_destination_id)
        debug(f"Bucket meta path: {bucket_meta_path}")
        
        if bucket_meta_path and os.path.exists(bucket_meta_path):
            debug(f"Bucket meta exists, attempting to read")
            try:
                bucket_meta = {"published_meta": _bucket_published_meta(bucket_meta_path)}
                debug(f"Bucket meta loaded successfully")
                
                if "published_meta" in bucket_meta and bucket_meta["published_meta"]:
                    published_meta = bucket_meta["published_meta"]
                    published_file = published_meta.get("filename")
                    published_at = published_meta.get("published_at", "")
                    raw_url = published_meta.get("raw_url")
                    thumbnail_url = _same_origin(published_meta.get("thumbnail_url"))
                    
                    debug(f"Found published file in published_meta: {published_file}")
                    debug(f"URLs from published_meta: raw_url={raw_url}, thumbnail_url={thumbnail_url}")
                    
                    from routes.bucketer import bucket_path as get_bucket_path
                    bucket_dir = get_bucket_path(publish_destination_id)
                    base_output_dir = Path(bucket_dir).parent
                    
                    file_ext = Path(published_file).suffix if published_file else ".jpg"
                    
                    published_info_path = base_output_dir / f"{publish_destination_id}{file_ext}.json"
                    meta = {}
                    
                    if published_info_path.exists():
                        try:
                            with open(published_info_path, 'r') as f:
                                meta = json.load(f)
                                debug(f"Using metadata from published info file at {published_info_path}")
                        except Exception as e:
                            debug(f"Error reading published info file: {e}")
                            
                            try:
                                published_source_path = bucket_dir / published_file
                                if published_source_path.exists():
                                    source_sidecar = sidecar_path(published_source_path)
                                    if source_sidecar.exists():
                                        with open(source_sidecar, 'r') as f:
                                            meta = json.load(f)
                                            debug(f"Using metadata from source sidecar: {source_sidecar}")
                            except Exception as nested_e:
                                debug(f"Error reading source sidecar: {nested_e}")
                    
                    if not meta and "metadata" in published_meta:
                        meta = published_meta.get("metadata", {})
                        debug(f"Using metadata from published_meta")
                    
                    return {
                        "published": published_file,
                        "published_at": published_at,
                        "raw_url": raw_url,
                        "thumbnail_url": thumbnail_url,
                        "meta": meta
                    }
                
                else:
                    debug(f"No published_meta in bucket_meta or it's empty")
            except Exception as e:
                error(f"Error reading bucket metadata for {publish_destination_id}: {e}")
        else:
            debug(f"No bucket meta found, falling back to get_image_from_target")
        
        debug(f"Using get_image_from_target as fallback")
        image_info = get_image_from_target(publish_destination_id, thumbnail=False)
        debug(f"get_image_from_target returned {'success' if image_info else 'None'}")
        
        if image_info and "local_path" in image_info:
            file_path = Path(image_info["local_path"])
            raw_name = image_info.get("raw_name", file_path.name)
            debug(f"Found image: {raw_name} at {file_path}")
            
            meta = {}
            base_output_dir = file_path.parent
            published_info_path = base_output_dir / f"{publish_destination_id}{file_path.suffix}.json"
            
            if published_info_path.exists():
                try:
                    with open(published_info_path, 'r') as f:
                        meta = json.load(f)
                        debug(f"Using metadata from published info file")
                except Exception as e:
                    debug(f"Error reading published info file: {e}")
            
            if not meta:
                from routes.utils import sidecar_path
                sc_path = sidecar_path(file_path)
                
                if sc_path and os.path.exists(sc_path):
                    debug(f"Found sidecar at {sc_path}")
                    try:
                        with open(sc_path, 'r') as f:
                            meta = json.load(f)
                    except Exception as e:
                        debug(f"Error reading sidecar: {e}")
                        pass
            
            raw_url = image_info.get("raw_url", str(file_path))
            
            file_suffix = file_path.suffix.lower()
            if file_suffix in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
                thumbnail_url = raw_url
            elif file_suffix in ['.mp4', '.webm', '.mov']:
                thumbnail_url = _video_frame_url(raw_url)
                info(f"Using API URL for thumbnail: {thumbnail_url}")
            else:
                thumbnail_url = "/static/placeholder.jpg"
            
            try:
                from routes.bucketer import load_meta
                bucket_meta = load_meta(publish_destination_id)
                if "published_meta" in bucket_meta and bucket_meta["published_meta"]:
                    debug(f"Replacing raw_name with published_meta filename")
                    raw_name = bucket_meta["published_meta"]["filename"]
                    if "raw_url" in bucket_meta["published_meta"]:
                        raw_url = bucket_meta["published_meta"]["raw_url"]
                    if "thumbnail_url" in bucket_meta["published_meta"]:
                        thumbnail_url = bucket_meta["published_meta"]["thumbnail_url"]
            except Exception as e:
                debug(f"Error accessing bucket metadata: {e}")
            
            return {
                "published": raw_name,
                "published_at": meta.get("when_generated", ""),
                "raw_url": raw_url,
                "thumbnail_url": thumbnail_url,
                "meta": meta
            }
        else:
            debug(f"No image found for {publish_destination_id}")
        
        debug(f"No published info found for {publish_destination_id}")
        return {}
        
    except Exception as e:
        error(f"Error in get_published_info: {e}")
        return {}

def choose_from_bucket(publish_destination_id: str, mode: str, bucket=None, tag: str | None = None,
                       day: str | None = None, current: str | None = None, also_tag: str | None = None,
                       also_every=None, walk: dict | None = None) -> dict:
    """What a display of `mode` would put up, without putting it up: {"filename", "bucket"}, or {"nothing": True}
    when the scope leaves nothing, or {"error": ...}. `current`: what the screen shows (default: what it does show).
    `also_tag`: every picture carrying this tag joins the choice too, whatever its day (in its window, as always), all
    in made order (owner, 3 Dec: the-beast's next / previous step through the approved cards with the day's set).
    `also_every` (with also_tag, for Next and Previous): instead, the walk keeps the clock's rhythm, one of those
    pictures after every `also_every` of the rest, chosen as Fair chooses (owner, 3 Dec: "if I hit 'next' repeatedly it
    should simulate what will happen"; the-beast's clock puts a card after every 3 of the day's set). Where the walk is
    (`walk`: {"set": the last of the rest shown, "since": how many since a card}) comes back as "walk", for the caller
    to keep: display_from_bucket keeps it per screen, the replay in its sandbox.
    display_from_bucket shows it; the app's replay walks a screen's Next with it in a sandbox (routes/transitions.py),
    so the two can't drift apart (owner, 1 Dec)."""
    if isinstance(bucket, str) and "," in bucket:
        bucket = [b.strip() for b in bucket.split(",") if b.strip()]
    buckets = list(bucket) if isinstance(bucket, (list, tuple)) and bucket else [bucket or publish_destination_id]
    bucket = buckets[0]
    from routes import bucket_select
    where = {}                                # a chosen name -> its bucket
    chosen_from = {"files": [], "candidates": 0}
    if len(buckets) > 1 and day and str(day).strip().lower() == "latest":   # the newest day across them all
        from routes.bucket_select import pool_days
        day = max((pool_days(b, tag=tag) for b in buckets), default=None) or day
    for b in buckets:
        got = bucket_select.pool(b, tag=tag, day=day)
        chosen_from["candidates"] += got["candidates"]
        for f in got["files"]:
            if f not in where:
                where[f] = b
    also_tag = str(also_tag or "").strip() or None
    try:
        also_every = int(also_every or 0) if also_tag and mode in ("Next", "Previous") else 0
    except (TypeError, ValueError):
        also_every = 0
    if also_every > 0:
        return _walk_with_cards(publish_destination_id, mode, buckets, where, tag, also_tag, also_every, current,
                                walk)
    if also_tag:
        for b in buckets:
            got = bucket_select.pool(b, tag=also_tag)
            chosen_from["candidates"] += got["candidates"]
            for f in got["files"]:
                where.setdefault(f, b)
    chosen_from["files"] = sorted(where) if len(buckets) > 1 or also_tag else list(where)
    favorites = chosen_from["files"]          # the favourites, or with a tag every picture carrying it; in window
    debug(f"Found {len(favorites)} of {chosen_from['candidates']} to choose from in bucket {bucket}"
          + (f" tagged {tag}" if tag else ""))

    if not favorites:
        if not tag and not day and not chosen_from["candidates"]:
            error(f"No favorites found in bucket {bucket}.")
            return {"error": f"No favorites found in bucket {bucket}."}
        return {"nothing": True}

    current_image = current if current is not None else get_published_info(publish_destination_id).get("published")
    debug(f"Current published image for {publish_destination_id}: {current_image}")
    
    if mode == "Next" or mode == "Previous":
        debug(f"{mode} mode - checking if current image {current_image} is in favorites")
        
        current_pos = -1
        
        if current_image in favorites:
            current_pos = favorites.index(current_image)
            debug(f"Found current image directly at position {current_pos}")
        else:
            for i, fav in enumerate(favorites):
                if os.path.basename(fav) == current_image:
                    current_pos = i
                    debug(f"Found current image by basename at position {current_pos}")
                    break
        
        if current_pos < 0 and current_image:
            # a still's clip is on the screen (its "gentle life" mp4 goes up after it): step from its still, not from
            # the start (owner, 3 Dec: pressing next went back to the first card each time a clip had come in)
            still = _clip_still(publish_destination_id, current_image)
            if still in favorites:
                current_pos = favorites.index(still)
                debug(f"Current image is the clip of {still}, at position {current_pos}")

        if current_pos >= 0:
            if mode == "Next":
                next_pos = (current_pos + 1) % len(favorites)
                filename = favorites[next_pos]
                debug(f"Current image found at position {current_pos} in favorites. Next position is {next_pos}, filename: {filename}")
            else:  # mode == "Previous"
                prev_pos = (current_pos - 1) % len(favorites)
                filename = favorites[prev_pos]
                debug(f"Current image found at position {current_pos} in favorites. Previous position is {prev_pos}, filename: {filename}")
        else:
            filename = favorites[0]
            debug(f"Current image not found in favorites. Using first favorite: {filename}")
    elif mode == "Fair":    # airtime shared by weight, the votes counted (routes/bucket_select.py "fair shares")
        filename = bucket_select.fair_pick(publish_destination_id, favorites)
        debug(f"Fair mode - selected: {filename}")
    else:  # mode == "Random"
        filename = random.choice(favorites)
        debug(f"Random mode - selected: {filename}")

    return {"filename": filename, "bucket": where.get(filename, bucket), "pool": favorites}


def _clip_still(screen: str, name: str | None):
    """The still a clip on the screen was made from (its sidecar's `still`), else None."""
    if not name:
        return None
    try:
        from routes.bucket_api import bucket_path
        from routes.utils import sidecar_path
        side = json.loads(sidecar_path(bucket_path(screen) / os.path.basename(name)).read_text("utf-8"))
        return side.get("still") if isinstance(side, dict) else None
    except Exception:
        return None


def _walk_with_cards(screen, mode, buckets, where, tag, also_tag, every, current, walk):
    """Next / Previous in the clock's rhythm (choose_from_bucket's also_every): the rest in order, both ways, and a card
    (Fair) after every `every` of them."""
    from routes import bucket_select
    order = sorted(where) if len(buckets) > 1 else list(where)          # the day's set, as Next walks it alone
    cards = {}
    for b in buckets:
        for f in bucket_select.pool(b, tag=also_tag)["files"]:
            if f not in where:
                cards.setdefault(f, b)
    card_list = sorted(cards)
    if not order and not card_list:
        return {"nothing": True}
    current = current if current is not None else get_published_info(screen).get("published")
    walk = dict(walk if walk is not None else bucket_select.walk_state(screen))
    at = current if current in order else _clip_still(screen, current)
    if at in order:
        if walk.get("set") != at:        # the clock (or someone) put it up: a card is due as on the clock, after it
            walk = {**walk, "set": at, "since": every}
    elif current in cards:
        walk["since"] = 0
    else:
        walk.setdefault("since", every)
    since = int(walk.get("since") or 0)
    if card_list and (since >= every or not order):
        sandbox = walk.get("shares")              # the replay's own airtime record; a screen's is its ledger
        filename = bucket_select.fair_pick(screen, card_list, ledger=sandbox)
        debug(f"{mode} (with cards) - a card after {since}: {filename}")
        nxt = {"set": walk.get("set"), "since": 0}
        if sandbox is not None:
            from routes.bucket_api import bucket_path
            nxt["shares"] = bucket_select.fair_advance(sandbox, card_list, filename, bucket_path(cards[filename]))
        return {"filename": filename, "bucket": cards[filename], "pool": card_list, "walk": nxt}
    last = walk.get("set")
    if last in order and mode == "Previous" and current in cards:
        i = order.index(last)                     # back from a card: the one shown before it
    elif last in order:
        i = order.index(last) + (1 if mode == "Next" else -1)
    else:
        i = 0 if mode == "Next" else -1
    filename = order[i % len(order)]
    debug(f"{mode} (with cards) - the next of the set: {filename}")
    return {"filename": filename, "bucket": where[filename], "pool": order,
            "walk": {"set": filename, "since": since + 1,
                     **({"shares": walk["shares"]} if walk.get("shares") is not None else {})}}


def display_from_bucket(
    publish_destination_id: str,
    mode: str,
    silent: bool = False,
    bucket: str | None = None,
    tag: str | None = None,
    day: str | None = None,
    transition: bool = False,
    also_tag: str | None = None,
    also_every=None,
) -> dict:
    """
    Display an image from a bucket based on the specified mode.
    
    Args:
        publish_destination_id: ID of the destination to display to
        mode: Display mode - "Next", "Random", "Previous", "Fair" (airtime shared by weight and votes), or "Blank"
        silent: If True, suppress overlay display
        bucket: whose favourites (default the destination's own), e.g. the Library's (owner, 25 Nov: "show
            favourites from library"); a still's clip comes with it as from any bucket
        tag: choose only among the bucket's pictures carrying this tag, favourites or not (owner, 30 Nov: "a
            specified (optional) tag scopes the selection logic for a given command")
        day: choose only among the bucket's pictures made that day ("today", "yesterday" or a date), favourites or
            not (routes/bucket_select.py; owner, 1 Dec)
        transition: change with the transition made for the pair, if there is one, as a schedule's publish does
        also_tag: the pictures carrying this tag join the choice too, whatever their day (choose_from_bucket)
        also_every: with also_tag, Next / Previous put one of those after every this many, as the clock does

    A picture outside its own showing window (its sidecar's show_from / show_until; routes/bucket_select.py) is never
    chosen. When that, or the tag, leaves nothing to show, nothing changes on the screen and the answer is
    {"success": True, "nothing": True}: a schedule can ask for "a card if there is one" without a test.

    Returns:
        dict with success status and optional error message
    """
    # bucket: one, or several (a list, or names with commas): with a tag or a day the choice runs over all of them in
    # made order, e.g. a room's day set made across its screens (owner, 1 Dec)
    if isinstance(bucket, str) and "," in bucket:
        bucket = [b.strip() for b in bucket.split(",") if b.strip()]
    buckets = list(bucket) if isinstance(bucket, (list, tuple)) and bucket else [bucket or publish_destination_id]
    bucket = buckets[0]
    debug(f"display_from_bucket called for {publish_destination_id} with mode={mode}, silent={silent}")
    
    if mode not in ["Next", "Random", "Previous", "Fair", "Blank"]:
        error(f"Invalid display mode: {mode}. Must be 'Next', 'Random', 'Previous', 'Fair', or 'Blank'.")
        return {"success": False, "error": f"Invalid display mode: {mode}. Must be 'Next', 'Random', 'Previous', 'Fair', or 'Blank'."}

    if mode == "Blank":
        debug(f"Using blank mode for {publish_destination_id}")
        return publish_to_destination(
            source="",
            publish_destination_id=publish_destination_id,
            blank=True,
            silent=silent
        )

    chosen = choose_from_bucket(publish_destination_id, mode, bucket=buckets if len(buckets) > 1 else bucket,
                                tag=tag, day=day, also_tag=also_tag, also_every=also_every)
    if chosen.get("error"):
        error(chosen["error"])
        return {"success": False, "error": chosen["error"]}
    if chosen.get("nothing"):
        return {"success": True, "nothing": True}
    filename, where = chosen["filename"], {chosen["filename"]: chosen["bucket"]}

    from routes.bucket_api import bucket_path
    image_path = bucket_path(where.get(filename, bucket)) / filename
    debug(f"Image path constructed: {image_path}")

    if not image_path.exists():
        error(f"Selected file {filename} does not exist at path {image_path}")
        return {"success": False, "error": f"Selected file {filename} not found in bucket"}

    result = publish_to_destination(
        source=image_path,
        publish_destination_id=publish_destination_id,
        skip_bucket=True,
        silent=silent,
        transition=transition,
    )
    
    debug(f"publish_to_destination result: {'success' if result.get('success') else 'failed'}")
    if result.get("success") and (mode == "Fair" or "walk" in chosen):
        from routes import bucket_select
        try:
            if "walk" in chosen:
                bucket_select.set_walk_state(publish_destination_id, chosen["walk"])
            if mode == "Fair" or chosen["walk"].get("since") == 0:      # a card: its airtime counts
                bucket_select.fair_shown(publish_destination_id, chosen.get("pool") or [], filename, image_path.parent)
        except Exception as e:
            error(f"Fair share not noted for {publish_destination_id}: {e}")
    return result
