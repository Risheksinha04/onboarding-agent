"""
state_store.py
---------------
Lightweight persistence layer for onboarding conversation state.

Each employee's onboarding is tracked as one record, keyed by their email
address, containing:
  - the email thread identifiers (Message-IDs) so replies/follow-ups stay
    in the same thread
  - the fields collected so far
  - the conversation status (INITIATED / AWAITING_INFO / COMPLETE)
  - a full message log (for audit / debugging)

Implemented as a simple JSON file so the reference implementation has zero
external dependencies. In production this would be swapped for a real
database (Postgres/SQLite/DynamoDB) behind the same get/save interface.
"""

import json
import os
import threading
from datetime import datetime, timezone

from . import config

_lock = threading.Lock()


def _ensure_store_dir():
    os.makedirs(os.path.dirname(os.path.abspath(config.STATE_FILE)), exist_ok=True)


def _load_all() -> dict:
    _ensure_store_dir()
    if not os.path.exists(config.STATE_FILE):
        return {}
    with open(config.STATE_FILE, "r") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return {}


def _save_all(data: dict):
    _ensure_store_dir()
    with open(config.STATE_FILE, "w") as f:
        json.dump(data, f, indent=2, default=str)


def new_record(employee_email: str, employee_name_hint: str, thread_subject: str, root_message_id: str) -> dict:
    return {
        "employee_email": employee_email,
        "employee_name_hint": employee_name_hint,
        "thread_subject": thread_subject,
        "root_message_id": root_message_id,
        "message_ids_seen": [root_message_id] if root_message_id else [],
        "status": "INITIATED",
        "fields": {k: None for k in config.REQUIRED_FIELDS},
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "log": [],
    }


def get(employee_email: str):
    with _lock:
        data = _load_all()
    return data.get(employee_email.lower())


def save(record: dict):
    record["updated_at"] = datetime.now(timezone.utc).isoformat()
    with _lock:
        data = _load_all()
        data[record["employee_email"].lower()] = record
        _save_all(data)


def all_records() -> dict:
    with _lock:
        return _load_all()


def append_log(record: dict, direction: str, subject: str, body: str):
    """direction: 'outbound' (agent -> employee) or 'inbound' (employee -> agent)"""
    record["log"].append(
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "direction": direction,
            "subject": subject,
            "body": body,
        }
    )


def missing_fields(record: dict):
    return [f for f, v in record["fields"].items() if not v]


def is_complete(record: dict) -> bool:
    return len(missing_fields(record)) == 0
