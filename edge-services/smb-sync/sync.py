"""
SMB Document Sync — Windows Service
Monitors intranet SMB share for new/changed PDFs and syncs them to the platform.

Two sync modes:
  1. Real-time: watchdog detects file changes immediately
  2. Fallback: full scan every 15 minutes (catches missed events)

Uploads via platform REST API — the backend stores to GCP Cloud Storage (dev)
or local Docker volume (prod).

Platform Phase 1 deliverable.
Run as a Windows Service via pywin32 in production.
For dev/test, run directly: python sync.py
"""
import os
import time
import hashlib
import logging
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import httpx
from watchdog.observers import Observer
from watchdog.observers.polling import PollingObserver
from watchdog.events import FileSystemEventHandler, FileCreatedEvent, FileModifiedEvent
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

# ---- Config from .env ----
SMB_WATCH_PATH     = os.getenv("SMB_WATCH_PATH", "C:\\Documents\\Maintenance")
API_ENDPOINT       = os.getenv("SMB_API_ENDPOINT", "http://localhost:8000/api/v1/documents/upload")
API_KEY            = os.getenv("PLC_API_KEY", "")
SYNC_INTERVAL_MIN  = int(os.getenv("SMB_SYNC_INTERVAL_MINUTES", "15"))
STATE_DB           = os.getenv("SMB_STATE_DB_PATH", "smb_sync_state.db")
USE_POLLING        = os.getenv("SMB_USE_POLLING", "false").lower() == "true"  # True for network drives


# ---- State DB ----
# Tracks content hash of each synced file so we only upload on real changes.

def init_state_db(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS synced_files (
            path         TEXT PRIMARY KEY,
            content_hash TEXT NOT NULL,
            synced_at    TEXT NOT NULL
        )
    """)
    conn.commit()
    return conn


def get_stored_hash(conn: sqlite3.Connection, path: str) -> str | None:
    row = conn.execute("SELECT content_hash FROM synced_files WHERE path=?", (path,)).fetchone()
    return row[0] if row else None


def store_hash(conn: sqlite3.Connection, path: str, content_hash: str):
    conn.execute(
        "INSERT INTO synced_files (path, content_hash, synced_at) VALUES (?, ?, ?) "
        "ON CONFLICT(path) DO UPDATE SET content_hash=excluded.content_hash, synced_at=excluded.synced_at",
        (path, content_hash, datetime.now(timezone.utc).isoformat())
    )
    conn.commit()


# ---- File operations ----

def compute_hash(filepath: str) -> str:
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def infer_doc_type(filepath: str) -> str:
    """Infer document type from folder name or filename keywords."""
    p = filepath.lower()
    if any(k in p for k in ["electrical", "elec", "schematic"]):
        return "electrical_drawing"
    if any(k in p for k in ["mechanical", "mech"]):
        return "mechanical_drawing"
    if any(k in p for k in ["manual", "instruction", "procedure"]):
        return "manual"
    if any(k in p for k in ["work_instruction", "wi_", "sop"]):
        return "work_instruction"
    if any(k in p for k in ["safety", "msds", "sds", "lockout", "loto"]):
        return "safety_document"
    return "other"


def upload_file(filepath: str, content_hash: str) -> bool:
    """Upload a PDF to the platform document storage API."""
    try:
        with open(filepath, "rb") as f:
            resp = httpx.post(
                API_ENDPOINT,
                files={"file": (Path(filepath).name, f, "application/pdf")},
                data={
                    "smb_source_path": filepath,
                    "content_hash": content_hash,
                    "doc_type": infer_doc_type(filepath),
                },
                headers={"X-API-Key": API_KEY},
                timeout=120,
            )
            resp.raise_for_status()
            logger.info(f"Synced: {filepath}")
            return True
    except Exception as e:
        logger.error(f"Upload failed [{filepath}]: {e}")
        return False


def should_sync(conn: sqlite3.Connection, filepath: str) -> tuple[bool, str]:
    """Returns (should_upload, content_hash). Only upload if hash changed."""
    try:
        current_hash = compute_hash(filepath)
    except Exception as e:
        logger.warning(f"Could not hash {filepath}: {e}")
        return False, ""
    stored = get_stored_hash(conn, filepath)
    return (stored != current_hash), current_hash


def process_file(conn: sqlite3.Connection, filepath: str):
    """Check if file changed and upload if so."""
    if not filepath.lower().endswith(".pdf"):
        return
    do_sync, content_hash = should_sync(conn, filepath)
    if do_sync:
        if upload_file(filepath, content_hash):
            store_hash(conn, filepath, content_hash)


# ---- Watchdog handler ----

class PDFChangeHandler(FileSystemEventHandler):
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def on_created(self, event: FileCreatedEvent):
        if not event.is_directory:
            process_file(self.conn, event.src_path)

    def on_modified(self, event: FileModifiedEvent):
        if not event.is_directory:
            process_file(self.conn, event.src_path)

    def on_moved(self, event):
        if not event.is_directory:
            process_file(self.conn, event.dest_path)


# ---- Full scan ----

def full_scan(conn: sqlite3.Connection, watch_path: str):
    """Walk all PDFs — uploads any new or changed files."""
    logger.info(f"Full scan: {watch_path}")
    count = 0
    for pdf in Path(watch_path).rglob("*.pdf"):
        process_file(conn, str(pdf))
        count += 1
    logger.info(f"Full scan complete — {count} PDF(s) checked")


# ---- Main loop ----

def run():
    watch_path = SMB_WATCH_PATH

    if not Path(watch_path).exists():
        logger.error(f"Watch path does not exist: {watch_path}")
        logger.error("Update SMB_WATCH_PATH in .env — use a local folder for dev/test")
        return

    conn = init_state_db(STATE_DB)

    # Use PollingObserver for network/SMB drives (more reliable than inotify-style)
    ObserverClass = PollingObserver if USE_POLLING else Observer
    observer = ObserverClass()
    observer.schedule(PDFChangeHandler(conn), watch_path, recursive=True)
    observer.start()

    logger.info(f"SMB Sync started — watching: {watch_path}")
    logger.info(f"Full scan interval: {SYNC_INTERVAL_MIN} min | API: {API_ENDPOINT}")

    # Initial full scan on startup
    full_scan(conn, watch_path)
    last_scan = time.time()

    try:
        while True:
            now = time.time()
            if now - last_scan >= SYNC_INTERVAL_MIN * 60:
                full_scan(conn, watch_path)
                last_scan = now
            time.sleep(30)
    except KeyboardInterrupt:
        logger.info("Stopping...")
    finally:
        observer.stop()
        observer.join()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%H:%M:%S",
    )
    run()
