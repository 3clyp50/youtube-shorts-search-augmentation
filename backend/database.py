"""Database utility module for YouTube Shorts Selector.
All SQL statements are kept simple on purpose; replacing `sqlite3` with SQLAlchemy
would be straightforward thanks to the CRUD-style helper functions.
"""

import os
import sqlite3
from pathlib import Path
from typing import List, Tuple

BASE_DIR = Path(__file__).resolve().parent.parent / "database"
BASE_DIR.mkdir(exist_ok=True)
DB_PATH = BASE_DIR / "videos.db"

# SQL schema – kept in sync at startup
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS videos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id TEXT NOT NULL UNIQUE,
    video_url TEXT NOT NULL,
    keywords TEXT NOT NULL,
    status TEXT NOT NULL,               -- DISCOVERED | SAVED | SKIPPED | DOWNLOADING | DOWNLOADED | FAILED
    title TEXT,
    thumbnail TEXT,
    filepath TEXT,                      -- Path to the downloaded video file
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
);
"""

def get_connection() -> sqlite3.Connection:
    """Return a connection with `row_factory` configured to dict-like rows."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_columns(conn):
    cur = conn.execute("PRAGMA table_info(videos)")
    cols = {row[1] for row in cur.fetchall()}
    required = {"title", "thumbnail", "filepath"}
    for col in required - cols:
        conn.execute(f"ALTER TABLE videos ADD COLUMN {col} TEXT")


def init_db() -> None:
    """Ensure the database and required tables exist."""
    with get_connection() as conn:
        conn.executescript(SCHEMA_SQL)
        _ensure_columns(conn)
        conn.commit()


# CRUD helpers -------------------------------------------------------------

def create_video(video_id: str, video_url: str, keywords: str, title: str = None, thumbnail: str = None) -> None:
    """Insert a new video with a 'DISCOVERED' status, ignoring duplicates."""
    with get_connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO videos (video_id, video_url, keywords, status, title, thumbnail) VALUES (?, ?, ?, 'DISCOVERED', ?, ?)",
            (video_id, video_url, keywords, title, thumbnail),
        )
        conn.commit()


def update_video_status(video_id: str, status: str) -> None:
    """Update the status of a video (e.g., to 'SAVED' or 'SKIPPED')."""
    status = status.upper()
    with get_connection() as conn:
        conn.execute(
            "UPDATE videos SET status = ? WHERE video_id = ?",
            (status, video_id),
        )
        conn.commit()


def update_video_download_path(video_id: str, filepath: str) -> None:
    """Update the video status to DOWNLOADED and store its local filepath."""
    with get_connection() as conn:
        conn.execute(
            "UPDATE videos SET status = 'DOWNLOADED', filepath = ? WHERE video_id = ?",
            (filepath, video_id),
        )
        conn.commit()


def save_video(video_id: str, video_url: str, keywords: str, status: str, title: str = None, thumbnail: str = None) -> None:
    """Upsert a video with the given final status (used by the legacy /video endpoint)."""
    status = status.upper()
    with get_connection() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO videos (video_id, video_url, keywords, status, title, thumbnail) VALUES (?, ?, ?, ?, ?, ?)",
            (video_id, video_url, keywords, status, title, thumbnail),
        )
        conn.commit()


def get_video_by_id(video_id: str) -> dict:
    """Fetch a single video by its ID."""
    with get_connection() as conn:
        cur = conn.execute("SELECT * FROM videos WHERE video_id = ?", (video_id,))
        return cur.fetchone()


def is_video_processed(video_id: str) -> bool:
    """Return True if the video has been either saved or skipped."""
    with get_connection() as conn:
        cur = conn.execute("SELECT 1 FROM videos WHERE video_id = ? LIMIT 1", (video_id,))
        return cur.fetchone() is not None


def get_all_saved_videos() -> List[Tuple[str, str, str, str, str]]:
    """Return list of (video_id, video_url, title, thumbnail, status) for videos that are at least saved.

    We purposely expose videos whose status is one of SAVED, DOWNLOADING, or DOWNLOADED so that
    the frontend can show real-time progress without losing the reference once the background task
    moves the video to the next state.
    """
    with get_connection() as conn:
        cur = conn.execute(
            """
            SELECT video_id, video_url, title, thumbnail, status
            FROM videos
            WHERE status IN ('SAVED','DOWNLOADING','DOWNLOADED','EDITING','EDITED')
            ORDER BY timestamp DESC
            """
        )
        return [
            (
                row["video_id"],
                row["video_url"],
                row["title"],
                row["thumbnail"],
                row["status"],
            )
            for row in cur.fetchall()
        ]

def get_history_videos() -> List[dict]:
    """Return a list of all processed videos (saved, skipped, etc.)."""
    with get_connection() as conn:
        cur = conn.execute(
            """
            SELECT video_id, video_url, title, thumbnail, status, timestamp
            FROM videos
            WHERE status != 'DISCOVERED'
            ORDER BY timestamp DESC
            """
        )
        return [dict(row) for row in cur.fetchall()]


def delete_video(video_id: str) -> None:
    """Permanently delete a video record from the database."""
    with get_connection() as conn:
        conn.execute("DELETE FROM videos WHERE video_id = ?", (video_id,))
        conn.commit() 