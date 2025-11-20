
from __future__ import annotations

import asyncio
import time
from typing import Any, Dict

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from .routes import tasks, robots
from . import db

app = FastAPI(title="DeMech Pro v2.5 Coordinator API")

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


@app.on_event("shutdown")
async def _shutdown() -> None:
    t = getattr(app.state, "_expiry_task", None)
    if t is not None:
        t.cancel()


async def _expiry_worker() -> None:
    """
    Periodically mark expired or over-retried tasks as FAILED.

    This keeps the task queue honest even if clients misbehave.
    """
    while True:
        try:
            changed = db.mark_expired()
            if changed:
                # Cheap feedback mechanism for now; in a real deployment
                # this would go to structured logs.
                pass
        except Exception:
            # We never want expiry maintenance to bring the API down.
            pass
        await asyncio.sleep(5.0)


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

    This intentionally exposes only a tiny set of gauges for now.
    """
    tasks_all = db.list_tasks()
    robots = db.list_robots()
    lines = []
    lines.append("# HELP demech_tasks_total Total number of tasks")
    lines.append("# TYPE demech_tasks_total gauge")
    lines.append(f"demech_tasks_total {len(tasks_all)}")
    by_status = {}
    for t in tasks_all:
        by_status[t["status"]] = by_status.get(t["status"], 0) + 1
    for status, count in by_status.items():
        lines.append(
            f'demech_tasks_status{{status="{status.lower()}"}} {count}'
        )

    lines.append("# HELP demech_robots_total Total number of robots")
    lines.append("# TYPE demech_robots_total gauge")
    lines.append(f"demech_robots_total {len(robots)}")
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
