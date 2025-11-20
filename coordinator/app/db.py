
"""
SQLite based persistence layer for the DeMech coordinator.

This module is intentionally small and explicit. It does not try to be an
ORM. All SQL statements are written out so the data model stays easy to
audit and extend.

The database lives in a single file next to the coordinator package by
default, but the location can be overridden with the COORDINATOR_DB_PATH
environment variable.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

_DB_LOCK = threading.Lock()


def _db_path() -> str:
    env = os.getenv("COORDINATOR_DB_PATH")
    if env:
        return env
    # Default: coordinator/coordinator.db relative to this file.
    root = Path(__file__).resolve().parents[2]
    return str(root / "coordinator" / "coordinator.db")


def _connect() -> sqlite3.Connection:
    path = _db_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(drop_existing: bool = False) -> None:
    """
    Initialize the coordinator database.

    If drop_existing is True, the existing DB file will be removed first.
    This is mainly used in tests to start from a clean state.
    """
    path = _db_path()
    if drop_existing and os.path.exists(path):
        os.remove(path)

    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    robot_pk TEXT,
                    payload_json TEXT NOT NULL,
                    telemetry_root TEXT,
                    leaf_hashes_json TEXT,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                )
                """
            )
            conn.commit()
        finally:
            conn.close()


def _row_to_task(row: sqlite3.Row) -> Dict[str, Any]:
    payload = json.loads(row["payload_json"])
    leaf_hashes = json.loads(row["leaf_hashes_json"]) if row["leaf_hashes_json"] else None
    return {
        "id": row["id"],
        "status": row["status"],
        "robot_pk": row["robot_pk"],
        "payload": payload,
        "telemetry_root": row["telemetry_root"],
        "leaf_hashes": leaf_hashes,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def create_task(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Insert a new task in PENDING state.

    The payload is an arbitrary JSON serializable structure that the
    coordinator and edge agents can agree on.
    """
    import secrets

    task_id = secrets.token_hex(8)
    now = time.time()
    record = {
        "id": task_id,
        "status": "PENDING",
        "robot_pk": None,
        "payload_json": json.dumps(payload),
        "telemetry_root": None,
        "leaf_hashes_json": None,
        "created_at": now,
        "updated_at": now,
    }
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO tasks (
                    id, status, robot_pk, payload_json,
                    telemetry_root, leaf_hashes_json,
                    created_at, updated_at
                )
                VALUES (:id, :status, :robot_pk, :payload_json,
                        :telemetry_root, :leaf_hashes_json,
                        :created_at, :updated_at)
                """,
                record,
            )
            conn.commit()
        finally:
            conn.close()
    # Hydrate into external representation.
    return {
        "id": task_id,
        "status": "PENDING",
        "robot_pk": None,
        "payload": payload,
        "telemetry_root": None,
        "leaf_hashes": None,
        "created_at": now,
        "updated_at": now,
    }


def list_tasks() -> List[Dict[str, Any]]:
    """
    Return all tasks, newest first.
    """
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT * FROM tasks ORDER BY created_at DESC")
            rows = cur.fetchall()
        finally:
            conn.close()
    return [_row_to_task(r) for r in rows]


def get_task(task_id: str) -> Optional[Dict[str, Any]]:
    """
    Look up a single task by id.
    """
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
            row = cur.fetchone()
        finally:
            conn.close()
    return _row_to_task(row) if row else None


def assign_next_task(robot_pk: str) -> Optional[Dict[str, Any]]:
    """
    Claim the next PENDING task for a given robot.

    This picks the oldest PENDING task, marks it as ASSIGNED and records
    which robot claimed it. The updated record is returned. If there is
    no pending task, None is returned.
    """
    now = time.time()
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT * FROM tasks WHERE status = 'PENDING' ORDER BY created_at ASC LIMIT 1"
            )
            row = cur.fetchone()
            if not row:
                return None
            task_id = row["id"]
            cur.execute(
                """
                UPDATE tasks
                SET status = ?, robot_pk = ?, updated_at = ?
                WHERE id = ?
                """,
                ("ASSIGNED", robot_pk, now, task_id),
            )
            conn.commit()
            cur.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
            updated = cur.fetchone()
        finally:
            conn.close()
    return _row_to_task(updated)


def store_report(task_id: str, telemetry_root: str, leaf_hashes: List[str]) -> None:
    """
    Attach a telemetry Merkle root and leaf hashes to a task.

    The coordinator does not try to interpret individual leaves here. It
    only stores enough information to later reconstruct Merkle proofs.
    """
    now = time.time()
    payload = json.dumps(leaf_hashes)
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                UPDATE tasks
                SET telemetry_root = ?, leaf_hashes_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (telemetry_root, payload, now, task_id),
            )
            conn.commit()
        finally:
            conn.close()


def get_report(task_id: str) -> Optional[Dict[str, Any]]:
    """
    Return the telemetry_root and leaf_hashes for a task, if present.
    """
    task = get_task(task_id)
    if not task:
        return None
    if not task["telemetry_root"] or task["leaf_hashes"] is None:
        return None
    return {
        "task_id": task["id"],
        "telemetry_root": task["telemetry_root"],
        "leaf_hashes": task["leaf_hashes"],
    }


def update_status(task_id: str, status: str) -> None:
    """
    Update the status of a task.

    This does not apply any business rules. It is up to the caller to
    enforce sane state transitions.
    """
    now = time.time()
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "UPDATE tasks SET status = ?, updated_at = ? WHERE id = ?",
                (status, now, task_id),
            )
            conn.commit()
        finally:
            conn.close()
