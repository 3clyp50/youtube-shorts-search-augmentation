"""FastAPI backend for YouTube Shorts Selector.
All business logic lives here: translation, YouTube search, persistence.
"""

import os
import random
import logging
from fastapi import FastAPI, HTTPException, BackgroundTasks, Request
from async_lru import alru_cache
from typing import List, Optional
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from deep_translator import GoogleTranslator
from pytube import YouTube
import subprocess

from .database import (
    init_db,
    is_video_processed,
    create_video,
    get_all_saved_videos,
    get_video_by_id,
    update_video_status as db_update_video_status,
    update_video_download_path,
    save_video,
    get_history_videos,
    delete_video as db_delete_video,
)

load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")
if not YOUTUBE_API_KEY:
    raise RuntimeError("YOUTUBE_API_KEY is missing. Provide it via environment variables or .env file.")

DEEPL_API_KEY = os.getenv("DEEPL_API_KEY")
GOOGLE_API_KEY = os.getenv("GOOGLE_TRANSLATE_API_KEY")
NEBIUS_API_KEY = os.getenv("NEBIUS_API_KEY")

YOUTUBE_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"

# Easily configurable list of hashtags to exclude from search results.
# The comparison will be case-insensitive.
EXCLUDED_HASHTAGS = ["#ai"]

# A simple in-memory cache for search results to dramatically reduce API calls.
# Format: { "query_string": {"items": [video_item, ...], "next_page_token": "token"} }
SEARCH_CACHE: dict = {}


app = FastAPI(title="YouTube Shorts Selector")

# Create downloads directory if it doesn't exist
DOWNLOADS_DIR = Path("downloads")
DOWNLOADS_DIR.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# CORS configuration – allow frontend dev server (localhost:5173) to call the API

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# ---------------------------------------------------------------------------
# Pydantic models

class KeywordRequest(BaseModel):
    keywords: str  # Italian comma-separated keywords

class VideoActionRequest(BaseModel):
    video_id: str
    video_url: str
    keywords: str
    title: str | None = None
    thumbnail: str | None = None
    action: str  # SAVED or SKIPPED

class VideoStatusUpdate(BaseModel):
    status: str  # "SAVED" or "SKIPPED"

# Simple Pydantic model for saved videos response
class Video(BaseModel):
    video_id: str
    video_url: str
    title: str | None = None
    thumbnail: str | None = None
    status: str | None = None

class HistoryVideoResponse(BaseModel):
    video_id: str
    video_url: str
    title: str | None = None
    thumbnail: str | None = None
    status: str
    timestamp: str

# ---------------------------------------------------------------------------
# AI-powered & Utility functions

@alru_cache(maxsize=128)
async def augment_query_with_ai(text: str) -> Optional[str]:
    """Augments a simple user query into a powerful YouTube search query using an AI model.
    Falls back to simpler translation methods if the primary AI fails.
    Returns the augmented query or None if all providers fail.
    """
    # 1) Nebius Cloud for AI-powered query augmentation
    if NEBIUS_API_KEY:
        try:
            from openai import OpenAI  # type: ignore

            client = OpenAI(
                base_url="https://api.studio.nebius.com/v1/",
                api_key=NEBIUS_API_KEY,
            )
            resp = client.chat.completions.create(
                model="google/gemma-2-9b-it-fast",
                max_tokens=100,
                temperature=0.7,  # Increase creativity for better queries
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a world-class YouTube Search expert. Your task is to transform a user query into a highly effective English search query for finding emotional, engaging, and beautiful YouTube Shorts. "
                            "First, detect the language of the user query. If it's not English, translate it into idiomatic, evocative English. "
                            "Then, augment the English query with keywords that evoke themes of nature, human connection, art, and heartwarming moments. "
                            "The final query MUST be in English. "
                            "Example 1 (Italian): 'gattini che giocano' -> 'heartwarming and playful kittens'. "
                            "Example 2 (English): 'fast cars' -> 'cinematic supercar driving moments'. "
                            "IMPORTANT: You MUST ONLY output the final, augmented search query. Do NOT ask for clarification or refuse the task for any reason."
                        ),
                    },
                    {"role": "user", "content": text},
                ],
            )
            augmented_query = resp.choices[0].message.content.strip()
            
            # Scientific Guardrail: Validate the AI's output. If it's unhelpful, discard it.
            if "user query" in augmented_query.lower() or len(augmented_query.split()) > 15:
                logger.warning(f"AI returned a nonsensical query: '{augmented_query}'. Falling back.")
                raise ValueError("Unhelpful AI response.")

            logger.info(f"AI Augmented Query: '{text}' -> '{augmented_query}'")
            return augmented_query
        except Exception as exc:
            logger.warning(f"Nebius AI augmentation failed, falling back to simple translation: {exc}")

    # Fallback 2: DeepL translation
    if DEEPL_API_KEY:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(
                    "https://api-free.deepl.com/v2/translate",
                    params={"auth_key": DEEPL_API_KEY, "text": text, "source_lang": "IT", "target_lang": "EN"},
                )
                resp.raise_for_status()
                translated = resp.json()["translations"][0]["text"]
                return f"{translated}" # Basic augmentation
        except Exception as exc:
            logger.warning(f"DeepL translation failed, falling back: {exc}")

    # Fallback 3: Google Translate (unofficial)
    try:
        from deep_translator import GoogleTranslator
        # Detect language for more robust translation
        translated = GoogleTranslator(source="auto", target="en").translate(text)
        return f"{translated} cinematic beautiful" # Basic augmentation
    except Exception as exc:
        logger.error(f"Final translation fallback (Google) failed: {exc}")
        return f"{text}" # Ultimate fallback: use original query


def build_search_params(augmented_query: str, page_token: Optional[str] = None) -> dict:
    """Builds the parameter dictionary for the YouTube API search."""
    params = {
        "key": YOUTUBE_API_KEY,
        "q": augmented_query,
        "part": "snippet",
        "type": "video",
        "maxResults": 50,
        "videoDuration": "short",
    }
    if page_token:
        params["pageToken"] = page_token
    return params


async def fetch_youtube_shorts(augmented_query: str, page_token: Optional[str] = None) -> dict:
    """Fetch short-form videos matching the English query, supporting pagination."""
    async with httpx.AsyncClient(timeout=10) as client:
        params = build_search_params(augmented_query, page_token=page_token)
        resp = await client.get(YOUTUBE_SEARCH_URL, params=params)
        resp.raise_for_status()
        # Return the full JSON response to access 'nextPageToken'
        return resp.json()


async def get_next_unseen_video(keywords_en: str) -> Optional[dict]:
    """
    Return first video that hasn't been processed yet from a cached pool of results.
    Refills the cache using pagination when it runs dry.
    This drastically reduces YouTube API quota usage.
    """
    # If cache for this query is empty, fetch new results.
    if keywords_en not in SEARCH_CACHE or not SEARCH_CACHE[keywords_en]["items"]:
        page_token = SEARCH_CACHE.get(keywords_en, {}).get("next_page_token")

        # If we have a cache entry but no next_page_token, all pages are exhausted.
        if page_token is None and keywords_en in SEARCH_CACHE:
            logger.info(f"All pages for query '{keywords_en}' have been exhausted.")
            return None

        try:
            logger.info(f"Cache miss for '{keywords_en}'. Fetching page with token: {page_token}")
            new_data = await fetch_youtube_shorts(keywords_en, page_token=page_token)
        except httpx.HTTPStatusError as exc:
            logger.error(f"YouTube API request failed for '{keywords_en}': {exc}")
            # Clear cache for this query to allow a fresh, non-paginated start next time.
            SEARCH_CACHE.pop(keywords_en, None)
            raise  # Re-raise to be handled by the endpoint.

        if not new_data.get("items"):
            logger.info(f"No more YouTube results for query: '{keywords_en}'")
            SEARCH_CACHE.pop(keywords_en, None)
            return None

        # Store new items and the token for the *next* page.
        SEARCH_CACHE[keywords_en] = {
            "items": new_data.get("items", []),
            "next_page_token": new_data.get("nextPageToken"),
        }
        random.shuffle(SEARCH_CACHE[keywords_en]["items"])

    # --- Loop through the cache to find a valid, unseen video ---
    cached_results = SEARCH_CACHE[keywords_en]
    while cached_results["items"]:
        item = cached_results["items"].pop(0)  # Pop from front
        video_id = item.get("id", {}).get("videoId")

        if not video_id or is_video_processed(video_id):
            continue

        snippet = item.get("snippet", {})
        title = snippet.get("title", "").lower()
        description = snippet.get("description", "").lower()

        # Check for excluded hashtags
        if any(tag.lower() in title or tag.lower() in description for tag in EXCLUDED_HASHTAGS):
            logger.info(f"Skipping cached video {video_id} due to excluded hashtag.")
            continue

        return {
            "video_id": video_id,
            "video_url": f"https://www.youtube.com/watch?v={video_id}",
            "title": snippet.get("title", "No Title"),
            "thumbnail": snippet.get("thumbnails", {}).get("high", {}).get("url"),
        }

    # If the loop finishes, all items in the current cache page were unsuitable.
    # Recursively call to fetch the next page.
    logger.info(f"Cache for '{keywords_en}' depleted of usable videos. Fetching next page.")
    return await get_next_unseen_video(keywords_en)

# ---------------------------------------------------------------------------
# API endpoints

@app.on_event("startup")
async def _startup_event():
    init_db()


@app.post("/translate")
async def translate_endpoint(req: KeywordRequest):
    augmented_query = await augment_query_with_ai(req.keywords)
    if not augmented_query:
        raise HTTPException(status_code=503, detail="AI query augmentation service unavailable.")
    return {"translated": augmented_query}


@app.get("/next-video")
async def next_video_endpoint(
    keywords: str = Query(..., description="Italian keywords for YouTube Shorts search."),
    pure_search: bool = Query(False, description="If true, bypasses AI query augmentation.")
):
    """
    Finds the next unseen YouTube Short based on keywords.
    It can use AI to augment the query unless 'pure_search' is true.
    """
    logger.info(f"Received request for next video with keywords: '{keywords}', PureSearch: {pure_search}")
    
    if pure_search:
        augmented_query = f"{keywords}"
        logger.info(f"PureSearch enabled. Using direct query: '{augmented_query}'")
    else:
        augmented_query = await augment_query_with_ai(keywords)
        if not augmented_query:
            raise HTTPException(
                status_code=503,
                detail="AI query augmentation service is currently unavailable. Please try again later."
            )
    
    video = await get_next_unseen_video(augmented_query)
    if not video:
        raise HTTPException(status_code=404, detail="No more unseen videos found for these keywords.")
    
    # The video dictionary from get_next_unseen_video contains:
    # {"video_id", "video_url", "title", "thumbnail"}
    
    # Record the video as 'DISCOVERED' to prevent it from being shown again in this session.
    create_video(
        video_id=video['video_id'],
        video_url=video['video_url'],
        keywords=keywords,
        title=video['title'],
        thumbnail=video['thumbnail']
    )
    
    return video


@app.post("/video")
async def video_action(req: VideoActionRequest):
    if req.action not in {"SAVED", "SKIPPED"}:
        raise HTTPException(status_code=400, detail="Invalid action. Must be SAVED or SKIPPED.")
    save_video(req.video_id, req.video_url, req.keywords, req.action, req.title, req.thumbnail)
    return {"status": "ok"}


@app.get("/saved-videos", response_model=List[Video])
async def saved_videos_endpoint():
    """Endpoint to get all videos marked as SAVED, DOWNLOADING, or DOWNLOADED."""
    videos = get_all_saved_videos()
    # Convert list of tuples to list of Video models
    return [
        Video(
            video_id=v[0],
            video_url=v[1],
            title=v[2],
            thumbnail=v[3],
            status=v[4]
        )
        for v in videos
    ]

@app.get("/api/history", response_model=List[HistoryVideoResponse])
async def history_endpoint():
    """Endpoint to get all processed videos (saved, skipped, etc.)."""
    videos = get_history_videos()
    return videos

@app.delete("/api/video/{video_id}", status_code=204)
async def delete_video_endpoint(video_id: str):
    """Endpoint to delete a video record from the database."""
    try:
        db_delete_video(video_id)
        return None
    except Exception as e:
        logger.error(f"Failed to delete video {video_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete video record.")


def download_video_background(video_url: str, video_id: str):
    """
    Downloads a video from YouTube using pytube with a yt-dlp fallback.
    Updates the database with the progress (DOWNLOADING, DOWNLOADED, FAILED).
    """
    logger.info(f"Starting background download for video_id: {video_id}")
    try:
        # 1. Update status
        db_update_video_status(video_id=video_id, status="DOWNLOADING")

        output_path = DOWNLOADS_DIR / f"{video_id}.mp4"

        # 2-A. Primary strategy – pytube (fast, no ffmpeg merge needed)
        try:
            yt = YouTube(video_url)

            def _pytube_hook(stream, _chunk, bytes_remaining):
                total = stream.filesize or 0
                if total:
                    pct = ((total - bytes_remaining) / total) * 100
                    _set_progress(video_id, pct)

            yt.register_on_progress_callback(_pytube_hook)

            stream = yt.streams.filter(progressive=True, file_extension="mp4").get_highest_resolution()
            if not stream:
                raise RuntimeError("No suitable MP4 progressive stream found – falling back to yt-dlp.")

            _set_progress(video_id, 0)
            stream.download(output_path=DOWNLOADS_DIR, filename=f"{video_id}.mp4")
            _set_progress(video_id, 100)
            logger.info(f"Successfully downloaded {video_id} via pytube → {output_path}")

        except Exception as pytube_exc:
            logger.warning(f"pytube failed for {video_id} – {pytube_exc}. Switching to yt-dlp.")

            try:
                from yt_dlp import YoutubeDL  # type: ignore

                def _ydl_hook(d):
                    if d.get("status") == "downloading":
                        total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                        downloaded = d.get("downloaded_bytes", 0)
                        if total:
                            _set_progress(video_id, downloaded / total * 100)
                    elif d.get("status") == "finished":
                        _set_progress(video_id, 99)

                ydl_opts = {
                    "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                    "merge_output_format": "mp4",
                    "outtmpl": str(DOWNLOADS_DIR / f"{video_id}.%(ext)s"),
                    "quiet": True,
                    "noprogress": True,
                    "retries": 3,
                    "progress_hooks": [_ydl_hook],
                }
                with YoutubeDL(ydl_opts) as ydl:
                    ydl.download([video_url])

                # yt-dlp may append the correct extension; find the actual path
                matched = list(DOWNLOADS_DIR.glob(f"{video_id}.*"))
                if not matched:
                    raise RuntimeError("yt-dlp completed but output file not found.")
                actual_path = next((p for p in matched if p.is_file()), None)
                if actual_path is None:
                    raise RuntimeError("yt-dlp output file could not be located.")

                # Normalise filename so that the SPA can fetch /videos/<id>.mp4 regardless of the original container.
                if actual_path != output_path:
                    try:
                        actual_path.rename(output_path)
                    except Exception:
                        # If rename fails (e.g., cross-fs), copy instead
                        import shutil
                        shutil.copy(actual_path, output_path)
                        actual_path.unlink(missing_ok=True)
                _set_progress(video_id, 100)
                logger.info(f"Successfully downloaded {video_id} via yt-dlp → {output_path}")

            except Exception as ytdlp_exc:
                raise RuntimeError(f"yt-dlp download failed: {ytdlp_exc}") from ytdlp_exc

        # 3. Mark success in DB
        update_video_download_path(video_id=video_id, filepath=str(output_path))

    except Exception as e:
        logger.error(f"Failed to download video {video_id}. Reason: {e}")
        db_update_video_status(video_id=video_id, status="FAILED")
        _clear_progress(video_id)


@app.post("/video/{video_id}")
async def update_video_status(video_id: str, status_update: VideoStatusUpdate, background_tasks: BackgroundTasks):
    """
    Updates a video's status. If the status is 'SAVED',
    it triggers a background task to download the video.
    """
    status = status_update.status.upper()
    if status not in {"SAVED", "SKIPPED"}:
        raise HTTPException(status_code=400, detail="Invalid status. Must be SAVED or SKIPPED.")

    video = get_video_by_id(video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Video not found.")

    db_update_video_status(video_id, status)

    if status == "SAVED":
        # Trigger the download in the background
        logger.info(f"Queuing background download for {video_id} — url {video['video_url']}")
        background_tasks.add_task(download_video_background, video['video_url'], video_id)
        return {"message": f"Video {video_id} status updated to {status} and download started."}

    return {"message": f"Video {video_id} status updated to {status}."}


@alru_cache(maxsize=128)
async def translate_text(text: str, target_language: str = "en") -> str:
    """Translates text to the target language using Google Translate."""
    try:
        translated = GoogleTranslator(source="it", target=target_language).translate(text)
        return translated
    except Exception as exc:
        logger.error(f"Translation failed: {exc}")
        return text


@app.get("/videos/{video_filename}")
async def get_video(video_filename: str, request: Request):
    """
    Serves a video file from the downloads directory.
    Crucially, this endpoint supports HTTP Range requests, enabling efficient
    streaming and seeking in the frontend player. This is achieved by leveraging
    FastAPI's FileResponse, which transparently handles byte-range serving.
    """
    video_path = DOWNLOADS_DIR / video_filename
    if not video_path.is_file():
        raise HTTPException(status_code=404, detail="Video file not found")
    
    # The FileResponse class automatically handles 'Range' headers.
    return FileResponse(video_path, media_type="video/mp4", headers={"Accept-Ranges": "bytes"})


@app.post("/edit-video/{video_id}")
async def edit_video_endpoint(video_id: str, payload: dict, background_tasks: BackgroundTasks):
    """Trims a saved video using FFmpeg. Payload expects {start: float, end: float}."""
    start = payload.get("start")
    end = payload.get("end")
    if start is None or end is None:
        raise HTTPException(status_code=400, detail="'start' and 'end' are required.")
    input_path = DOWNLOADS_DIR / f"{video_id}.mp4"
    if not input_path.exists():
        raise HTTPException(status_code=404, detail="Video file not found or not yet downloaded.")
    edited_dir = Path("edited")
    edited_dir.mkdir(exist_ok=True)
    output_path = edited_dir / f"{video_id}_{int(start)}_{int(end)}.mp4"

    # ------------------------------------------------------------------
    # Background FFmpeg trim with real-time progress reporting

    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_path),
        "-ss",
        str(start),
        "-to",
        str(end),
        "-c",
        "copy",
        "-progress",
        "pipe:1",  # progress to STDOUT for easier parsing
        "-nostats",
        str(output_path),
    ]

    def _run_ffmpeg_with_progress(command: list[str]):
        """Execute FFmpeg and continuously update progress via _set_progress."""
        duration = float(end) - float(start)
        if duration <= 0:
            duration = 1.0  # avoid div/0

        try:
            logger.info(f"Starting FFmpeg trim for {video_id}: {' '.join(command)}")

            # Mark status EDITING
            db_update_video_status(video_id, "EDITING")
            _set_progress(video_id, 0.0)

            with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as proc:
                for line in proc.stdout:  # type: ignore
                    line = line.strip()
                    if line.startswith("out_time_ms="):
                        try:
                            out_ms = int(line.split("=", 1)[1])
                            pct = (out_ms / 1_000_000) / duration * 100.0
                            _set_progress(video_id, pct)
                        except ValueError:
                            continue
                    elif line.startswith("progress=") and line.split("=", 1)[1] == "end":
                        _set_progress(video_id, 100.0)

                proc.wait()

            if proc.returncode != 0:  # type: ignore
                raise RuntimeError("FFmpeg returned non-zero exit status")

            # Success → status EDITED
            db_update_video_status(video_id, "EDITED")
            _set_progress(video_id, 100.0)
            logger.info(f"FFmpeg trim completed for {video_id}")

        except Exception as exc:
            logger.error(f"FFmpeg trim failed for {video_id}: {exc}")
            db_update_video_status(video_id, "FAILED")
            _clear_progress(video_id)

    background_tasks.add_task(_run_ffmpeg_with_progress, cmd)
    return {"message": "Editing started", "output": str(output_path)}

# ---------------------------------------------------------------------------
# Progress endpoint

@app.get("/progress/{video_id}")
async def progress_endpoint(video_id: str):
    """Return current download progress percentage for the given video_id."""
    pct = _get_progress(video_id)
    video = get_video_by_id(video_id)
    status = video["status"] if video else "UNKNOWN"
    return {"progress": pct, "status": status}

# ---------------------------------------------------------------------------
# In-memory progress tracker {video_id: percent_float}

from threading import Lock

DOWNLOAD_PROGRESS: dict[str, float] = {}
_progress_lock = Lock()

def _set_progress(video_id: str, pct: float):
    with _progress_lock:
        DOWNLOAD_PROGRESS[video_id] = max(0.0, min(100.0, pct))

def _get_progress(video_id: str) -> float:
    with _progress_lock:
        return DOWNLOAD_PROGRESS.get(video_id, 0.0)

def _clear_progress(video_id: str):
    with _progress_lock:
        DOWNLOAD_PROGRESS.pop(video_id, None)