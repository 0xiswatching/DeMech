
from __future__ import annotations

import asyncio
import time
from typing import Any, Dict

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from .routes import tasks, robots
from . import db

app = FastAPI(title="DeMech Pro v2.6 Coordinator API")

# Mount routers.
app.include_router(tasks.router, prefix="/api/tasks")
app.include_router(robots.router, prefix="/api/robots")


@app.on_event("startup")
async def _startup() -> None:
    """
    Initialize the database and start background maintenance tasks.
    """
    db.init_db(drop_existing=False)
    app.state._expiry_task = asyncio.create_task(_expiry_worker())
    app.state._reconcile_task = asyncio.create_task(_reconcile_worker())


@app.on_event("shutdown")
async def _shutdown() -> None:
    for attr in ("_expiry_task", "_reconcile_task"):
        t = getattr(app.state, attr, None)
        if t is not None:
            t.cancel()


async async def _expiry_worker() -> None:
    """
    Periodically mark expired or over-retried tasks as FAILED.

    This keeps the task queue honest even if clients misbehave.
    """
    while True:
        try:
            db.mark_expired()
        except Exception:
            # We never want expiry maintenance to bring the API down.
            pass
        await asyncio.sleep(5.0)


async def _reconcile_worker() -> None:
    """
    Placeholder reconciliation loop.

    In a full deployment this is where you would hook in Solana RPC
    calls or other chain backends to cross-check tasks and payouts
    against the on-chain state.

    For now it simply touches the database periodically so it is easy
    to extend without changing the API surface.
    """
    while True:
        try:
            # A very small no-op reconciliation pass. This can be
            # extended later to compare local tasks with on-chain
            # program accounts.
            _ = db.list_tasks()
        except Exception:
            pass
        await asyncio.sleep(15.0)


@app.get("/health")
def health() -> Dict[str, Any]:
    """
    Basic liveness and a couple of quick stats.
    """
    tasks_all = db.list_tasks()
    total = len(tasks_all)
    pending = len([t for t in tasks_all if t["status"] == "PENDING"])
    assigned = len([t for t in tasks_all if t["status"] == "ASSIGNED"])
    completed = len([t for t in tasks_all if t["status"] == "COMPLETED"])
    failed = len([t for t in tasks_all if t["status"] == "FAILED"])
    return {
        "ok": True,
        "tasks": {
            "total": total,
            "pending": pending,
            "assigned": assigned,
            "completed": completed,
            "failed": failed,
        },
    }


@app.get("/metrics")
def metrics() -> str:
    """
    Very small Prometheus style metrics endpoint.

    v3.1 adds a couple of simple robot level counters so you can plug
    the coordinator into Grafana or a similar system and see at a
    glance how the fleet behaves.
    """
    tasks_all = db.list_tasks()
    robots = db.list_robots()
    lines: list[str] = []

    lines.append("# HELP demech_tasks_total Total number of tasks")
    lines.append("# TYPE demech_tasks_total gauge")
    lines.append(f"demech_tasks_total {len(tasks_all)}")
    by_status: dict[str, int] = {}
    for t in tasks_all:
        by_status[t["status"]] = by_status.get(t["status"], 0) + 1
    for status, count in by_status.items():
        lines.append(
            f'demech_tasks_status{{status="{status.lower()}"}} {count}'
        )

    lines.append("# HELP demech_robots_total Total number of robots")
    lines.append("# TYPE demech_robots_total gauge")
    lines.append(f"demech_robots_total {len(robots)}")

    lines.append("# HELP demech_robot_tasks_success Total successfully completed tasks per robot")
    lines.append("# TYPE demech_robot_tasks_success gauge")
    for r in robots:
        lines.append(
            f'demech_robot_tasks_success{{pk="{r["pk"]}"}} {int(r.get("success_count", 0))}'
        )

    lines.append("# HELP demech_robot_tasks_failed Total failed tasks per robot")
    lines.append("# TYPE demech_robot_tasks_failed gauge")
    for r in robots:
        lines.append(
            f'demech_robot_tasks_failed{{pk="{r["pk"]}"}} {int(r.get("failure_count", 0))}'
        )

    return "\n".join(lines) + "\n"


@app.websocket("/ws/tasks")
async def tasks_stream(ws: WebSocket) -> None:
    """
    Simple WebSocket feed that periodically pushes a snapshot of tasks.

    This is used by the demo web dashboard for live-ish updates.
    """
    await ws.accept()
    try:
        while True:
            items = db.list_tasks()
            await ws.send_json({"ts": time.time(), "tasks": items})
            await asyncio.sleep(1.0)
    except WebSocketDisconnect:
        return
    except Exception:
        await ws.close()


@app.websocket("/ws/robots")
async def robots_stream(ws: WebSocket) -> None:
    """
    WebSocket feed for robot state snapshots.
    """
    await ws.accept()
    try:
        while True:
            items = db.list_robots()
            await ws.send_json({"ts": time.time(), "robots": items})
            await asyncio.sleep(2.0)
    except WebSocketDisconnect:
        return
    except Exception:
        await ws.close()
