
"""
SQLite based persistence layer for the DeMech coordinator.

This module keeps the data model small and explicit. It handles three
main entities:

- tasks:   work units that should be executed by robots
- robots:  known robot actors with basic reputation and heartbeat data
- api_keys: simple tokens for authenticating robots and operator tools
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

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

    If drop_existing is True, the existing DB file will be removed
    first. This is mainly used in tests to start from a clean state.
    """
    path = _db_path()
    if drop_existing and os.path.exists(path):
        os.remove(path)

    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.cursor()
            # Task table
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    robot_pk TEXT,
                    payload_json TEXT NOT NULL,
                    telemetry_root TEXT,
                    leaf_hashes_json TEXT,
                    priority INTEGER NOT NULL,
                    deadline_unix REAL,
                    max_retry INTEGER NOT NULL,
                    attempts INTEGER NOT NULL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                )
                """
            )
            # Robots table
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS robots (
                    pk TEXT PRIMARY KEY,
                    label TEXT,
                    reputation REAL NOT NULL,
                    status TEXT NOT NULL,
                    stake_lamports INTEGER NOT NULL,
                    last_heartbeat REAL
                )
                """
            )
            # API keys table
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS api_keys (
                    token TEXT PRIMARY KEY,
                    label TEXT,
                    role TEXT NOT NULL,
                    robot_pk TEXT,
                    rate_limit_rps REAL NOT NULL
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
        "priority": row["priority"],
        "deadline_unix": row["deadline_unix"],
        "max_retry": row["max_retry"],
        "attempts": row["attempts"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }



def create_task(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Insert a new task in PENDING state.

    The payload is an arbitrary JSON serializable structure. Optional
    scheduling hints can be embedded:

    - payload["priority"] (int, default 0)
    - payload["deadline_unix"] (unix timestamp, optional)
    - payload["max_retry"] (int, default 3)
    """
    import secrets

    priority = int(payload.get("priority", 0)) if isinstance(payload, dict) else 0
    max_retry = int(payload.get("max_retry", 3)) if isinstance(payload, dict) else 3
    deadline_unix = None
    if isinstance(payload, dict):
        if "deadline_unix" in payload:
            deadline_unix = float(payload["deadline_unix"])
        elif "deadline" in payload:
            deadline_unix = float(payload["deadline"])

    task_id = secrets.token_hex(8)
    now = time.time()
    record = {
        "id": task_id,
        "status": "PENDING",
        "robot_pk": None,
        "payload_json": json.dumps(payload),
        "telemetry_root": None,
        "leaf_hashes_json": None,
        "priority": priority,
        "deadline_unix": deadline_unix,
        "max_retry": max_retry,
        "attempts": 0,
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
                    priority, deadline_unix, max_retry, attempts,
                    created_at, updated_at
                )
                VALUES (
                    :id, :status, :robot_pk, :payload_json,
                    :telemetry_root, :leaf_hashes_json,
                    :priority, :deadline_unix, :max_retry, :attempts,
                    :created_at, :updated_at
                )
                """,
                record,
            )
            conn.commit()
        finally:
            conn.close()
    # Return an external representation that matches _row_to_task.
    return {
        "id": task_id,
        "status": "PENDING",
        "robot_pk": None,
        "payload": payload,
        "telemetry_root": None,
        "leaf_hashes": None,
        "priority": priority,
        "deadline_unix": deadline_unix,
        "max_retry": max_retry,
        "attempts": 0,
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

    This prefers higher priority and earlier deadlines. It also skips
    tasks that already exhausted their retry budget.
    """
    now = time.time()
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT * FROM tasks
                WHERE status = 'PENDING'
                  AND attempts < max_retry
                  AND (deadline_unix IS NULL OR deadline_unix >= ?)
                ORDER BY priority DESC,
                         CASE WHEN deadline_unix IS NULL THEN 1 ELSE 0 END,
                         deadline_unix ASC,
                         created_at ASC
                LIMIT 1
                """,
                (now,),
            )
            row = cur.fetchone()
            if not row:
                return None
            task_id = row["id"]
            attempts = row["attempts"] + 1
            cur.execute(
                """
                UPDATE tasks
                SET status = ?, robot_pk = ?, attempts = ?, updated_at = ?
                WHERE id = ?
                """,
                ("ASSIGNED", robot_pk, attempts, now, task_id),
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


def mark_expired(now: Optional[float] = None) -> int:
    """
    Mark tasks as FAILED when their deadline has passed or retries are exhausted.

    Returns the number of tasks that were updated.
    """
    if now is None:
        now = time.time()
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                UPDATE tasks
                SET status = 'FAILED', updated_at = ?
                WHERE status IN ('PENDING', 'ASSIGNED')
                  AND (attempts >= max_retry OR (deadline_unix IS NOT NULL AND deadline_unix < ?))
                """,
                (now, now),
            )
            changed = cur.rowcount
            conn.commit()
        finally:
            conn.close()
    return changed


# Robot helpers --------------------------------------------------------------


def upsert_robot(
    pk: str,
    label: str = "",
    stake_lamports: int = 0,
    reputation: float = 0.0,
    status: str = "ACTIVE",
) -> None:
    now = time.time()
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO robots (pk, label, reputation, status, stake_lamports, last_heartbeat)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(pk) DO UPDATE SET
                    label=excluded.label,
                    reputation=excluded.reputation,
                    status=excluded.status,
                    stake_lamports=excluded.stake_lamports
                """,
                (pk, label, reputation, status, stake_lamports, now),
            )
            conn.commit()
        finally:
            conn.close()


def record_heartbeat(pk: str) -> None:
    now = time.time()
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "UPDATE robots SET last_heartbeat = ?, status = 'ACTIVE' WHERE pk = ?",
                (now, pk),
            )
            conn.commit()
        finally:
            conn.close()


def get_robot(pk: str) -> Optional[Dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT * FROM robots WHERE pk = ?", (pk,))
            row = cur.fetchone()
        finally:
            conn.close()
    if not row:
        return None
    return {
        "pk": row["pk"],
        "label": row["label"],
        "reputation": row["reputation"],
        "status": row["status"],
        "stake_lamports": row["stake_lamports"],
        "last_heartbeat": row["last_heartbeat"],
    }


def list_robots() -> List[Dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT * FROM robots ORDER BY pk ASC")
            rows = cur.fetchall()
        finally:
            conn.close()
    out = []
    for r in rows:
        out.append(
            {
                "pk": r["pk"],
                "label": r["label"],
                "reputation": r["reputation"],
                "status": r["status"],
                "stake_lamports": r["stake_lamports"],
                "last_heartbeat": r["last_heartbeat"],
            }
        )
    return out


# API key helpers ------------------------------------------------------------


def upsert_api_key(
    token: str,
    role: str,
    label: str = "",
    robot_pk: Optional[str] = None,
    rate_limit_rps: float = 5.0,
) -> None:
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO api_keys (token, label, role, robot_pk, rate_limit_rps)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(token) DO UPDATE SET
                    label=excluded.label,
                    role=excluded.role,
                    robot_pk=excluded.robot_pk,
                    rate_limit_rps=excluded.rate_limit_rps
                """,
                (token, label, role, robot_pk, rate_limit_rps),
            )
            conn.commit()
        finally:
            conn.close()


def get_api_key(token: str) -> Optional[Dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT * FROM api_keys WHERE token = ?", (token,))
            row = cur.fetchone()
        finally:
            conn.close()
    if not row:
        return None
    return {
        "token": row["token"],
        "label": row["label"],
        "role": row["role"],
        "robot_pk": row["robot_pk"],
        "rate_limit_rps": row["rate_limit_rps"],
    }
