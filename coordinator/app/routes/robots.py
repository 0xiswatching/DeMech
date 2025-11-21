
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException

from .. import db

router = APIRouter(tags=["robots"])


@router.post("/register")
def register_robot(body: Dict[str, Any]) -> Dict[str, Any]:
    """
    Register or update a robot in the coordinator database.

    Expected JSON body:

    {
      "pk": "<base58 robot pubkey>",
      "label": "optional human readable name",
      "stake_lamports": 0,
      "reputation": 0.0
    }
    """
    pk = body.get("pk")
    if not pk:
        raise HTTPException(status_code=400, detail="missing robot pk")

    label = body.get("label", "")
    stake = int(body.get("stake_lamports", 0))
    reputation = float(body.get("reputation", 0.0))
    capabilities = body.get("capabilities") or []

    # Normalise capabilities into a simple list of strings.
    if isinstance(capabilities, (str, bytes)):
        capabilities = [str(capabilities)]
    elif isinstance(capabilities, dict):
        capabilities = [str(k) for k, v in capabilities.items() if v]
    else:
        try:
            capabilities = [str(c) for c in capabilities]
        except Exception:
            capabilities = []

    db.upsert_robot(
        pk=pk,
        label=label,
        stake_lamports=stake,
        reputation=reputation,
        capabilities=capabilities,
    )
    robot = db.get_robot(pk)
    assert robot is not None
    return robot


@router.post("/heartbeat")
def heartbeat(body: Dict[str, Any]) -> Dict[str, Any]:
    """
    Record a heartbeat for a robot.

    The edge agent should call this periodically so the coordinator can
    tell if a robot went offline.
    """
    pk = body.get("pk")
    if not pk:
        raise HTTPException(status_code=400, detail="missing robot pk")

    if not db.get_robot(pk):
        # Auto-register with default values to keep the system forgiving.
        db.upsert_robot(pk=pk)

    db.record_heartbeat(pk)
    robot = db.get_robot(pk)
    assert robot is not None
    return robot


@router.get("/all")
def all_robots() -> List[Dict[str, Any]]:
    """
    Return all known robots.
    """
    return db.list_robots()
