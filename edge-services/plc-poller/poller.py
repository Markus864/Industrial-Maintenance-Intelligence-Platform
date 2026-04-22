"""
S7 PLC Poller
Polls Siemens S7 PLCs every 5 seconds (read-only) and forwards fault events
to the platform API. Uses SQLite as a local event buffer to handle
network interruptions without data loss.

Reads fault bit-flags from DB1 (DB_Faults) — see mock-plc/fault_db_map.json
for the TIA Portal data block layout.

Platform Phase 1 deliverable.
"""
import os
import time
import json
import sqlite3
import logging
from datetime import datetime, timezone

try:
    import snap7
    from snap7.util import get_bool
except ImportError:
    raise SystemExit("python-snap7 not installed. Run: pip install python-snap7")

import httpx
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

POLL_INTERVAL = int(os.getenv("PLC_POLL_INTERVAL_SECONDS", "5"))
API_ENDPOINT = os.getenv("PLC_API_ENDPOINT", "http://localhost:8000/api/v1/plc/events")
API_KEY = os.getenv("PLC_API_KEY", "")
BUFFER_DB = os.getenv("BUFFER_DB_PATH", "event_buffer.db")
MACHINES_FILE = os.path.join(os.path.dirname(__file__), "machines.json")
FAULT_MAP_FILE = os.path.join(os.path.dirname(__file__), "../../mock-plc/fault_db_map.json")

# Fault bit positions in DB1 (offset byte 0, bits 0-7)
FAULT_BITS: list[dict] = []


def load_config() -> tuple[list[dict], list[dict]]:
    with open(MACHINES_FILE) as f:
        machines = json.load(f)
    with open(FAULT_MAP_FILE) as f:
        fault_map = json.load(f)
    return machines, fault_map["variables"]


def init_buffer(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS event_buffer (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            asset_id      TEXT NOT NULL,
            fault_code    TEXT NOT NULL,
            fault_description TEXT,
            raw_payload   TEXT,
            occurred_at   TEXT NOT NULL,
            sent          INTEGER DEFAULT 0,
            created_at    TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    # Track previous fault state to detect transitions (not just current level)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fault_state (
            asset_id   TEXT NOT NULL,
            fault_code TEXT NOT NULL,
            active     INTEGER DEFAULT 0,
            PRIMARY KEY (asset_id, fault_code)
        )
    """)
    conn.commit()
    return conn


def get_previous_state(conn: sqlite3.Connection, asset_id: str, fault_code: str) -> bool:
    row = conn.execute(
        "SELECT active FROM fault_state WHERE asset_id=? AND fault_code=?",
        (asset_id, fault_code)
    ).fetchone()
    return bool(row[0]) if row else False


def set_state(conn: sqlite3.Connection, asset_id: str, fault_code: str, active: bool):
    conn.execute(
        "INSERT INTO fault_state (asset_id, fault_code, active) VALUES (?, ?, ?) "
        "ON CONFLICT(asset_id, fault_code) DO UPDATE SET active=excluded.active",
        (asset_id, fault_code, int(active))
    )
    conn.commit()


def poll_machine(machine: dict, fault_bits: list[dict]) -> list[dict]:
    """
    Read DB1 from the PLC and return a list of newly-activated fault events.
    Only generates an event on the RISING edge (fault becomes active).

    Uses db_get instead of db_read — db_read is broken for small DBs in snap7 2.x.
    db_get uploads the full block; fault data begins at byte 0.
    """
    client = snap7.client.Client()
    events = []
    try:
        client.connect(machine["ip"], machine["rack"], machine["slot"])
        db_num = machine.get("fault_db", 1)
        data = client.db_get(db_num)  # db_read broken in snap7 2.x for small DBs

        for fault in fault_bits:
            byte_offset, bit_offset = map(int, fault["offset"].split("."))
            is_active = get_bool(data, byte_offset, bit_offset)

            events.append({
                "asset_id": machine["asset_id"],
                "fault_code": fault["fault_code"],
                "fault_description": fault["description"],
                "is_active": is_active,
                "raw": {"byte": byte_offset, "bit": bit_offset, "value": int(is_active)},
            })
    except Exception as e:
        logger.warning(f"PLC read error [{machine['asset_id']} @ {machine['ip']}]: {e}")
    finally:
        try:
            client.disconnect()
        except Exception:
            pass
    return events


def buffer_event(conn: sqlite3.Connection, event: dict):
    conn.execute(
        "INSERT INTO event_buffer (asset_id, fault_code, fault_description, raw_payload, occurred_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (
            event["asset_id"],
            event["fault_code"],
            event.get("fault_description"),
            json.dumps(event.get("raw")),
            datetime.now(timezone.utc).isoformat(),
        ),
    )
    conn.commit()


def flush_buffer(conn: sqlite3.Connection):
    """Send buffered events to the platform API (50 at a time)."""
    rows = conn.execute(
        "SELECT id, asset_id, fault_code, fault_description, raw_payload, occurred_at "
        "FROM event_buffer WHERE sent=0 ORDER BY occurred_at LIMIT 50"
    ).fetchall()

    for row in rows:
        event_id, asset_id, fault_code, fault_description, raw_payload, occurred_at = row
        payload = {
            "asset_id": asset_id,
            "fault_code": fault_code,
            "fault_description": fault_description,
            "raw_payload": raw_payload,
            "occurred_at": occurred_at,
        }
        try:
            resp = httpx.post(
                API_ENDPOINT,
                json=payload,
                headers={"X-API-Key": API_KEY},
                timeout=10,
            )
            resp.raise_for_status()
            conn.execute("UPDATE event_buffer SET sent=1 WHERE id=?", (event_id,))
            conn.commit()
            logger.info(f"Sent event: {asset_id} / {fault_code}")
        except Exception as e:
            logger.warning(f"Send failed for event {event_id}: {e}")
            break  # Stop on first failure; retry next cycle


def run():
    machines, fault_bits = load_config()
    conn = init_buffer(BUFFER_DB)
    logger.info(f"PLC Poller started — {len(machines)} machine(s), poll every {POLL_INTERVAL}s")
    logger.info(f"API endpoint: {API_ENDPOINT}")

    while True:
        for machine in machines:
            events = poll_machine(machine, fault_bits)
            for event in events:
                was_active = get_previous_state(conn, event["asset_id"], event["fault_code"])
                is_active = event["is_active"]

                # Only record on rising edge (fault activation)
                if is_active and not was_active:
                    logger.info(f"FAULT DETECTED: {event['asset_id']} / {event['fault_code']}")
                    buffer_event(conn, event)

                if was_active != is_active:
                    set_state(conn, event["asset_id"], event["fault_code"], is_active)

        flush_buffer(conn)
        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%H:%M:%S",
    )
    run()
