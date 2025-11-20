
"""
Task routing for the DeMech coordinator.

These endpoints are what the edge agent and any operator tools talk to.
The FastAPI router uses a small SQLite persistence layer from
`coordinator.app.db` so tasks survive process restarts.

The module also exposes a couple of helper functions (`_build_merkle`
and `_merkle_path`) that are tested directly in unit tests and mirror
the behaviour of the edge agent MerkleBuilder.
"""

from __future__ import annotations

import hashlib
import time
from typing import Any, Dict, List, Tuple

from fastapi import APIRouter, HTTPException, Query

from .. import db
from edge_agent.app.telemetry.merkle import MerkleBuilder

router = APIRouter()

# Simple token bucket rate limiter per robot public key.
_RATE_BUCKETS: Dict[str, Tuple[float, float]] = {}
_LIMIT_RPS = 5.0
_INTERVAL = 1.0


def _allow(pk: str) -> bool:
    """
    Token bucket based rate limit per robot public key.

    This keeps abuse in check without adding complex dependencies.
    """
    now = time.time()
    tokens, last = _RATE_BUCKETS.get(pk, (_LIMIT_RPS, now))
    # Refill proportional to elapsed time.
    tokens = min(_LIMIT_RPS, tokens + (now - last) * _LIMIT_RPS / _INTERVAL)
    last = now
    if tokens < 1.0:
        _RATE_BUCKETS[pk] = (tokens, last)
        return False
    _RATE_BUCKETS[pk] = (tokens - 1.0, last)
    return True


# Merkle helpers are deliberately tiny wrappers around the edge agent implementation.


def _build_merkle(leaves: List[bytes]) -> Tuple[str, List[List[str]]]:
    builder = MerkleBuilder()
    return builder.build(leaves)


def _merkle_path(tree: List[List[str]], index: int) -> List[str]:
    return MerkleBuilder.path(tree, index)


@router.post("/create")
def create_task(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Create a new task.

    The `payload` field is an arbitrary JSON object that the coordinator
    and edge agents understand. It is not interpreted by the router.
    """
    pl = payload.get("payload") if isinstance(payload, dict) else {}
    if pl is None:
        pl = {}
    task = db.create_task(pl)
    return task


@router.get("/all")
def list_all_tasks() -> List[Dict[str, Any]]:
    """
    List all tasks currently known to the coordinator.

    This is mainly useful for debugging and operator dashboards.
    """
    return db.list_tasks()


@router.get("/next")
def next_task(pk: str = Query(..., description="Robot public key")) -> Dict[str, Any]:
    """
    Claim the next PENDING task for the given robot public key.

    If the rate limit is exceeded, this returns HTTP 429.
    If there is no pending task, an empty object is returned.
    """
    if not _allow(pk):
        raise HTTPException(status_code=429, detail="rate limit")
    task = db.assign_next_task(pk)
    if not task:
        return {}
    return task


@router.post("/report")
def report_task(inp: Dict[str, Any]) -> Dict[str, Any]:
    """
    Attach telemetry information to a task.

    Expected input JSON:
    {
      "task": "<task id>",
      "root": "<merkle root hex>",
      "pk": "<robot pubkey>",
      "leaf_hashes": ["<hex>", ...]
    }
    """
    task_id = inp.get("task")
    telemetry_root = inp.get("root")
    leaf_hashes = inp.get("leaf_hashes") or []
    if not task_id or not telemetry_root or not isinstance(leaf_hashes, list):
        raise HTTPException(status_code=400, detail="missing or invalid fields")

    task = db.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="task not found")

    # Persist the report.
    db.store_report(task_id, telemetry_root, list(map(str, leaf_hashes)))

    # Rebuild the Merkle tree from the same leaf hashes for sanity.
    leaves_bytes = [bytes.fromhex(h) for h in leaf_hashes]
    root_hex, _tree = _build_merkle(leaves_bytes)

    return {
        "task": task_id,
        "stored_root": telemetry_root,
        "recomputed_root": root_hex,
        "leaf_count": len(leaf_hashes),
    }


@router.get("/proof")
def get_proof(
    task: str = Query(..., description="Task id"),
    index: int = Query(..., ge=0, description="Leaf index within the telemetry set"),
) -> Dict[str, Any]:
    """
    Return a Merkle proof for a leaf of a given telemetry set.

    The coordinator reconstructs the tree from the stored leaf hashes and
    returns the sibling set that the on chain program or external tools
    can use to verify inclusion.
    """
    report = db.get_report(task)
    if not report:
        raise HTTPException(status_code=404, detail="report not found")

    leaf_hashes: List[str] = report["leaf_hashes"]
    if index < 0 or index >= len(leaf_hashes):
        raise HTTPException(status_code=400, detail="index out of range")

    leaves_bytes = [bytes.fromhex(h) for h in leaf_hashes]
    root_hex, tree = _build_merkle(leaves_bytes)
    siblings = _merkle_path(tree, index)

    return {
        "leaf": leaf_hashes[index],
        "index": index,
        "siblings": siblings,
        "root": root_hex,
    }


@router.post("/complete")
def complete(inp: Dict[str, Any]) -> Dict[str, Any]:
    """
    Mark a task as completed and paid.

    This does not trigger an on chain transaction itself. It simply
    updates the local coordinator view so operator tools and logs stay
    in sync with the on chain state.
    """
    task_id = inp.get("task")
    if not task_id:
        raise HTTPException(status_code=400, detail="missing task id")

    task = db.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="task not found")

    db.update_status(task_id, "COMPLETED")
    return {"paid": True, "task": task_id}
