"""WebSocket job progress stream."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.app.core.security import hostname_from_header

router = APIRouter(prefix="/api", tags=["ws"])


@router.websocket("/ws/jobs/{job_id}")
async def job_updates(websocket: WebSocket, job_id: str) -> None:
    app = websocket.app
    settings = app.state.settings
    host = hostname_from_header(websocket.headers.get("host", ""))
    allowed_hosts = {"127.0.0.1", "localhost", "::1"}
    if settings.allow_testserver:
        allowed_hosts.add("testserver")
    if host not in allowed_hosts:
        await websocket.close(code=1008)
        return
    origin = websocket.headers.get("origin")
    if origin and origin not in settings.origin_list():
        await websocket.close(code=1008)
        return

    jobs = app.state.jobs
    snapshot = jobs.get_job(job_id)
    if snapshot is None:
        await websocket.close(code=1008)
        return

    await websocket.accept()
    loop = asyncio.get_running_loop()
    queue = jobs.subscribe(job_id, loop)
    try:
        await websocket.send_json(snapshot)
        if snapshot["status"] in {"completed", "failed", "cancelled", "partial"}:
            return
        while True:
            try:
                payload = await asyncio.wait_for(queue.get(), timeout=20.0)
                await websocket.send_json(payload)
                if payload["status"] in {"completed", "failed", "cancelled", "partial"}:
                    return
            except asyncio.TimeoutError:
                current = jobs.get_job(job_id)
                if current is None:
                    return
                await websocket.send_json(current)
                if current["status"] in {"completed", "failed", "cancelled", "partial"}:
                    return
    except WebSocketDisconnect:
        return
    finally:
        jobs.unsubscribe(job_id, queue)
