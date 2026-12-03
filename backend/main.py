"""FastAPI + WebSocket server for the 800x480 MISLAB // OS Ground Station."""

from __future__ import annotations

import asyncio
import subprocess
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Set

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.state_manager import pair_bluetooth_device, scan_bluetooth_devices, scan_wifi_networks, state_manager

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"


class ConnectionManager:
    """Tracks active WebSocket clients for instant state synchronization."""

    def __init__(self) -> None:
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self.active_connections.discard(websocket)

    async def broadcast(self, message: dict) -> None:
        stale: list[WebSocket] = []
        for connection in list(self.active_connections):
            try:
                await connection.send_json(message)
            except Exception:
                stale.append(connection)
        for conn in stale:
            self.disconnect(conn)


manager = ConnectionManager()


async def _telemetry_loop() -> None:
    tick = 0
    while True:
        await asyncio.sleep(1.0)
        tick += 1
        changed = await asyncio.to_thread(state_manager.tick_background)
        if manager.active_connections and (changed or tick % 3 == 0):
            payload = await asyncio.to_thread(state_manager.refresh_telemetry)
            await manager.broadcast(payload)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    task = asyncio.create_task(_telemetry_loop())
    try:
        yield
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(title="MISLAB // Avionics Ground Station", version="1.0.0", lifespan=lifespan)


@app.middleware("http")
async def disable_static_cache(request: Request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response


app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
async def serve_index() -> FileResponse:
    return FileResponse(str(FRONTEND_DIR / "index.html"))


@app.get("/api/state")
async def get_state() -> dict:
    return state_manager.refresh_telemetry()


@app.get("/api/wifi-scan")
async def api_wifi_scan() -> dict:
    networks = await asyncio.to_thread(scan_wifi_networks)
    return {"networks": networks}


@app.get("/api/bt-scan")
async def api_bt_scan() -> dict:
    devices = await asyncio.to_thread(scan_bluetooth_devices)
    return {"devices": devices}


@app.post("/api/bt-pair")
async def api_bt_pair(payload: dict) -> dict:
    mac = str(payload.get("mac", ""))
    name = str(payload.get("name", "DEVICE"))
    sim = bool(state_manager.config.get("simulation_mode", True))
    return await asyncio.to_thread(pair_bluetooth_device, mac, name, sim)


def _get_git_rev() -> str:
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(BASE_DIR),
            capture_output=True,
            text=True,
            timeout=3,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:
        pass
    return "unknown"


def _run_git_sync() -> dict:
    try:
        before_rev = _get_git_rev()
        st = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(BASE_DIR),
            capture_output=True,
            text=True,
            timeout=5,
        )
        stashed = False
        if st.returncode == 0 and st.stdout.strip():
            stash_res = subprocess.run(
                ["git", "stash", "push", "-m", "mislab-auto-sync"],
                cwd=str(BASE_DIR),
                capture_output=True,
                text=True,
                timeout=8,
            )
            stashed = stash_res.returncode == 0 and "No local changes" not in (stash_res.stdout or "")

        res = subprocess.run(
            ["git", "pull", "--ff-only"],
            cwd=str(BASE_DIR),
            capture_output=True,
            text=True,
            timeout=15,
        )

        if stashed:
            subprocess.run(
                ["git", "stash", "pop"],
                cwd=str(BASE_DIR),
                capture_output=True,
                text=True,
                timeout=8,
            )

        after_rev = _get_git_rev()
        if res.returncode != 0:
            out = (res.stderr or res.stdout or "GIT PULL FAILED").strip()[:200]
        else:
            out = (res.stdout or res.stderr or "OK").strip()[:200]
        updated = res.returncode == 0 and (before_rev != after_rev or "Updating" in out)
        return {
            "ok": res.returncode == 0,
            "updated": updated,
            "before_rev": before_rev,
            "rev": after_rev,
            "output": out,
        }
    except Exception as exc:
        return {"ok": False, "updated": False, "rev": _get_git_rev(), "output": f"ERR: {exc}"}


@app.get("/api/system/git-info")
async def api_git_info() -> dict:
    rev = await asyncio.to_thread(_get_git_rev)
    return {"rev": rev}


@app.post("/api/system/git-sync")
async def api_git_sync() -> dict:
    return await asyncio.to_thread(_run_git_sync)


@app.post("/api/system/power/{action}")
async def api_system_power(action: str) -> dict:
    if action not in ("reboot", "shutdown"):
        return {"ok": False, "message": "Invalid power action"}
    if state_manager.config.get("simulation_mode", True):
        return {"ok": True, "simulated": True, "message": f"SIM MODE: {action.upper()} ACKNOWLEDGED"}
    cmd = ["sudo", "-n", "reboot"] if action == "reboot" else ["sudo", "-n", "shutdown", "-h", "now"]
    subprocess.Popen(cmd)
    return {"ok": True, "simulated": False, "message": f"{action.upper()} INITIATED"}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await manager.connect(websocket)
    try:
        await websocket.send_json(state_manager.refresh_telemetry())
        while True:
            data = await websocket.receive_json()
            updated_state = state_manager.handle_event(data)
            await manager.broadcast(updated_state)
    except WebSocketDisconnect:
        manager.disconnect(websocket)
