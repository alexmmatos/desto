"""FastAPI app: REST + WebSocket API and static frontend for the React + MUI dashboard.

Thin wrapper over DestoService (desto.core.service) - the same core the NiceGUI app and the
TUI/CLI use. This is the dashboard's production entry point (see desto.api.__main__), serving
the built web/dist frontend alongside the API on one port.
"""

import asyncio
import dataclasses
import os
import subprocess
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from loguru import logger
from pydantic import BaseModel

from desto import __version__
from desto.api import state
from desto.api.auth import PasswordAuthMiddleware, login_page_html, set_session_cookie
from desto.config import config as ui_settings
from desto.core import packages, scripts
from desto.core.auth import check_password, get_auth_config, safe_redirect_target
from desto.core.scheduled_jobs import ScheduleError
from desto.core.secrets import GLOBAL_SCOPE

app = FastAPI(title="desto API")

_auth_cfg = get_auth_config()

app.add_middleware(PasswordAuthMiddleware, password=_auth_cfg.password, storage_secret=_auth_cfg.storage_secret)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/login")
def login_form():
    return HTMLResponse(login_page_html())


@app.post("/login")
async def login_submit(request: Request):
    form = await request.form()
    redirect_to = safe_redirect_target(request.query_params.get("redirect_to"))
    if not check_password(str(form.get("password", "")), _auth_cfg.password):
        return HTMLResponse(login_page_html(error=True), status_code=401)
    response = RedirectResponse(redirect_to, status_code=303)
    set_session_cookie(response, _auth_cfg.storage_secret)
    return response


def _ok(data=None):
    return {"ok": True, **({"data": data} if data is not None else {})}


# --- Dashboard / sessions ------------------------------------------------------------


@app.get("/api/snapshot")
def get_snapshot():
    snap = state.service.snapshot()
    return jsonable_encoder(dataclasses.asdict(snap))


@app.get("/api/stats")
def get_stats():
    return dataclasses.asdict(state.system_monitor.read())


def _find_row(session_name: str):
    for row in state.service.snapshot().rows:
        if row.name == session_name:
            return row
    return None


@app.get("/api/sessions/{session_name}/usage_history")
def session_usage_history(session_name: str):
    row = _find_row(session_name)
    if row is None:
        raise HTTPException(404, "Session not found")
    return state.service.session_usage_history(row)


@app.get("/api/sessions/{session_name}/log")
def session_log(session_name: str, tail_lines: int = 500):
    log_file = state.service.get_log_file(session_name)
    if not log_file.is_file():
        raise HTTPException(404, "Log file not found")
    lines = log_file.read_text(errors="replace").splitlines()
    return {"lines": lines[-tail_lines:]}


class StopBody(BaseModel):
    pass


@app.post("/api/sessions/{session_name}/stop")
def stop_session(session_name: str):
    ok = state.service.kill_session(session_name)
    return _ok() if ok else HTTPException(400, "Could not stop session")


class RerunBody(BaseModel):
    command: str


@app.post("/api/sessions/{session_name}/rerun")
def rerun_session(session_name: str, body: RerunBody):
    new_name = state.service.get_unique_session_name(session_name)
    ok = state.service.start_tmux_session(new_name, body.command, env=None)
    if not ok:
        raise HTTPException(400, "Could not restart session")
    return _ok({"session_name": new_name})


@app.post("/api/sessions/kill_all")
def kill_all_sessions():
    state.service.kill_all_and_notify()
    return _ok()


@app.delete("/api/sessions/{session_name}")
def clear_session(session_name: str):
    ok = state.service.clear_session(session_name)
    return _ok() if ok else HTTPException(404, "Session not found")


# --- Scripts ---------------------------------------------------------------------------


def _script_list():
    files = scripts.list_scripts(state.service.SCRIPTS_DIR)
    return [{"filename": f, "type": scripts.script_type(f), "icon": scripts.script_icon(scripts.script_type(f))} for f in files]


@app.get("/api/scripts")
def list_scripts():
    return _script_list()


@app.get("/api/scripts/{filename}/content")
def get_script_content(filename: str):
    path = state.service.get_script_file(filename)
    if not path.is_file():
        raise HTTPException(404, "Script not found")
    return {"content": path.read_text(errors="replace")}


class SaveScriptBody(BaseModel):
    content: str


@app.put("/api/scripts/{filename}/content")
def save_script_content(filename: str, body: SaveScriptBody):
    path = state.service.get_script_file(filename)
    if not path.is_file():
        raise HTTPException(404, "Script not found")
    path.write_text(body.content)
    os.chmod(path, 0o755)
    return _ok()


class CreateScriptBody(BaseModel):
    name: str
    code: str = ""
    kind: str = "bash"


@app.post("/api/scripts")
def create_script(body: CreateScriptBody):
    try:
        path = scripts.create_script(state.service.SCRIPTS_DIR, body.name, body.code, body.kind)
    except Exception as e:
        raise HTTPException(400, str(e))
    return _ok({"filename": path.name})


class RunScriptBody(BaseModel):
    session_name: str
    arguments: str = "."


@app.post("/api/scripts/{filename}/run")
def run_script(filename: str, body: RunScriptBody):
    path = state.service.get_script_file(filename)
    if not path.is_file():
        raise HTTPException(404, "Script not found")
    command = scripts.launch_command(path, body.arguments, state.service.python_executable)
    env = state.service.secrets_store.env_for_script(filename)
    ok = state.service.start_tmux_session(body.session_name, command, env=env)
    if not ok:
        raise HTTPException(400, "Could not start session (name already in use?)")
    return _ok({"session_name": body.session_name})


class InvokeScriptBody(BaseModel):
    arguments: str = ""
    stdin: str = ""
    timeout: int = 30


@app.post("/api/scripts/{filename}/invoke")
def invoke_script(filename: str, body: InvokeScriptBody):
    """Run a script synchronously and return its output - a Lambda-style function call, not a tmux session."""
    path = state.service.get_script_file(filename)
    if not path.is_file():
        raise HTTPException(404, "Script not found")
    env = {**os.environ, **state.service.secrets_store.env_for_script(filename)}
    return scripts.run_sync(path, body.arguments, state.service.python_executable, env, body.stdin, body.timeout)


# --- Chain queue -------------------------------------------------------------------------


@app.get("/api/chain")
def get_chain():
    return [{"script_path": p, "arguments": a} for p, a in state.chain_queue]


class ChainAddBody(BaseModel):
    script_path: str
    arguments: str = "."


@app.post("/api/chain")
def add_to_chain(body: ChainAddBody):
    state.chain_queue.append((body.script_path, body.arguments))
    return _ok()


@app.delete("/api/chain")
def clear_chain():
    state.chain_queue.clear()
    return _ok()


class ChainRunBody(BaseModel):
    session_name: str


@app.post("/api/chain/run")
def run_chain(body: ChainRunBody):
    if not state.chain_queue:
        raise HTTPException(400, "Chain queue is empty")
    missing = next((Path(p) for p, _ in state.chain_queue if not Path(p).is_file()), None)
    if missing:
        raise HTTPException(400, f"Script not found: {missing.name}")
    command = scripts.chain_command(state.chain_queue, state.service.python_executable)
    env = {}
    for script_path, _ in state.chain_queue:
        env.update(state.service.secrets_store.env_for_script(Path(script_path).name))
    ok = state.service.start_tmux_session(body.session_name, command, env=env)
    if not ok:
        raise HTTPException(400, "Could not start chain session")
    count = len(state.chain_queue)
    state.chain_queue.clear()
    return _ok({"session_name": body.session_name, "script_count": count})


# --- Favorites -----------------------------------------------------------------------


@app.get("/api/favorites")
def list_favorites(q: str = ""):
    return [dataclasses.asdict(f) for f in state.service.list_favorites(q)]


class FavoriteBody(BaseModel):
    name: str
    command: str


@app.post("/api/favorites")
def add_favorite(body: FavoriteBody):
    fav = state.service.desto_manager.favorites_manager.add_favorite(body.name, body.command)
    if fav is None:
        raise HTTPException(400, "Could not add favorite (duplicate name?)")
    return dataclasses.asdict(fav)


@app.delete("/api/favorites/{favorite_id}")
def delete_favorite(favorite_id: str):
    ok = state.service.desto_manager.favorites_manager.delete_favorite(favorite_id)
    return _ok() if ok else HTTPException(404, "Favorite not found")


@app.delete("/api/favorites")
def clear_favorites():
    return _ok({"deleted": state.service.clear_all_favorites()})


class RunFavoriteBody(BaseModel):
    favorite_id: str
    name: str
    command: str


@app.post("/api/favorites/run")
def run_favorite(body: RunFavoriteBody):
    session_name = state.service.run_favorite(body.favorite_id, body.name, body.command)
    if not session_name:
        raise HTTPException(400, "Could not run favorite")
    return _ok({"session_name": session_name})


# --- Scheduled jobs --------------------------------------------------------------------


@app.get("/api/scheduled")
def list_scheduled():
    from desto.core.formatting import scheduled_job_rows

    jobs = scheduled_job_rows(state.service._get_scheduled_jobs_with_metadata())
    return [dataclasses.asdict(j) for j in jobs]


class ScheduleBody(BaseModel):
    session_name: str
    script_paths: list[str]
    arguments: str = "."
    when: str  # ISO datetime
    interval_minutes: Optional[int] = None


@app.post("/api/scheduled")
def schedule_job(body: ScheduleBody):
    from datetime import datetime

    paths = [Path(p) for p in body.script_paths]
    command = (
        scripts.launch_command(paths[0], body.arguments, state.service.python_executable)
        if len(paths) == 1
        else scripts.chain_command([(str(p), body.arguments) for p in paths], state.service.python_executable)
    )
    try:
        job_id = state.service.schedule_launch(
            body.session_name, command, body.script_paths, body.arguments, datetime.fromisoformat(body.when), body.interval_minutes
        )
    except ScheduleError as e:
        raise HTTPException(400, str(e))
    return _ok({"job_id": job_id})


@app.delete("/api/scheduled/{job_id}")
def cancel_scheduled(job_id: str):
    ok = state.service.cancel_scheduled_job(job_id)
    return _ok() if ok else HTTPException(404, "Job not found")


# --- Windowed schedules: "every N minutes, 08:00-17:00, Mon-Fri" style ------------------


@app.get("/api/windowed_schedules")
def list_windowed_schedules():
    return state.service.list_windowed_schedules()


class WindowedScheduleBody(BaseModel):
    name: str
    session_name: str
    script_paths: list[str]  # filenames in SCRIPTS_DIR
    arguments: str = "."
    weekdays: list[int]  # 0=Monday .. 6=Sunday
    start_time: str  # "HH:MM"
    end_time: str  # "HH:MM"
    interval_minutes: int


@app.post("/api/windowed_schedules")
def create_windowed_schedule(body: WindowedScheduleBody):
    paths = []
    for filename in body.script_paths:
        path = state.service.get_script_file(filename)
        if not path.is_file():
            raise HTTPException(404, f"Script not found: {filename}")
        paths.append(str(path))
    try:
        schedule_id = state.service.create_windowed_schedule(
            body.name,
            body.session_name,
            paths,
            body.arguments,
            body.weekdays,
            body.start_time,
            body.end_time,
            body.interval_minutes,
        )
    except ScheduleError as e:
        raise HTTPException(400, str(e))
    return _ok({"id": schedule_id})


@app.delete("/api/windowed_schedules/{schedule_id}")
def delete_windowed_schedule(schedule_id: str):
    ok = state.service.delete_windowed_schedule(schedule_id)
    return _ok() if ok else HTTPException(404, "Schedule not found")


# --- Secrets ---------------------------------------------------------------------------


@app.get("/api/secrets")
def list_secrets():
    store = state.service.secrets_store
    scopes = [GLOBAL_SCOPE] + store.list_scopes_with_secrets()
    return {scope: store.list_secrets(scope) for scope in scopes}


@app.get("/api/secrets/scripts")
def secrets_script_options():
    return scripts.list_scripts(state.service.SCRIPTS_DIR)


class SecretBody(BaseModel):
    name: str
    value: str
    scope: str = GLOBAL_SCOPE


@app.post("/api/secrets")
def add_secret(body: SecretBody):
    try:
        return state.service.secrets_store.add_secret(body.name, body.value, body.scope)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/secrets/{secret_id}/reveal")
def reveal_secret(secret_id: str):
    value = state.service.secrets_store.reveal(secret_id)
    if value is None:
        raise HTTPException(404, "Secret not found")
    return {"value": value}


@app.delete("/api/secrets/{secret_id}")
def delete_secret(secret_id: str):
    ok = state.service.secrets_store.delete_secret(secret_id)
    return _ok() if ok else HTTPException(404, "Secret not found")


# --- History (SQLite) -------------------------------------------------------------------


@app.get("/api/history")
def get_history(limit: int = 50, offset: int = 0, status: Optional[str] = None):
    store = state.service.desto_manager.sqlite_store
    if not store or not store.enabled:
        return {"enabled": False, "sessions": [], "total": 0}
    sessions = store.get_all_sessions(limit=limit, offset=offset, status=status)
    return {
        "enabled": True,
        "sessions": [dataclasses.asdict(s) for s in sessions],
        "total": store.get_session_count(status=status),
    }


# --- Python packages ---------------------------------------------------------------------


@app.get("/api/packages")
def list_packages():
    try:
        return packages.list_packages(state.service.python_executable)
    except subprocess.CalledProcessError as e:
        raise HTTPException(500, e.stderr or "pip list failed")


class InstallPackageBody(BaseModel):
    name: str


@app.post("/api/packages")
def install_package(body: InstallPackageBody):
    name = body.name.strip()
    if not name:
        raise HTTPException(400, "Package name is required")
    result = packages.install_package(name, state.service.python_executable)
    if not result["ok"]:
        raise HTTPException(400, result["output"][-4000:])
    return _ok(result)


# --- Settings --------------------------------------------------------------------------


@app.get("/api/settings")
def get_settings():
    return {
        "scripts_dir": str(state.service.SCRIPTS_DIR),
        "logs_dir": str(state.service.LOG_DIR),
        "python_executable": state.service.python_executable,
        "metrics_interval": ui_settings["metrics"]["interval"],
        "pushbullet_api_key": state.pushbullet_api_key(),
        "redis_connected": state.service.redis_client.is_connected(),
        "sqlite_enabled": bool(getattr(state.service.desto_manager.sqlite_store, "enabled", False)),
        "version": __version__,
    }


class SettingsBody(BaseModel):
    python_executable: str
    pushbullet_api_key: str = ""


@app.put("/api/settings")
def save_settings(body: SettingsBody):
    state.save_persisted_config(body.python_executable, body.pushbullet_api_key)
    return _ok()


@app.post("/api/settings/test_notification")
def test_notification():
    from datetime import datetime, timezone

    from desto.notifications import PushbulletNotifier

    api_key = state.pushbullet_api_key()
    if not api_key:
        raise HTTPException(400, "No Pushbullet API key configured")
    notifier = PushbulletNotifier(api_key=api_key)
    resp = notifier.notify_with_response(title="Desto Test Push", body=f"Test push from Desto at {datetime.now(timezone.utc).isoformat()}")
    if not resp.get("ok"):
        raise HTTPException(400, f"Push failed: {resp.get('status_code')}")
    return _ok()


# --- WebSockets --------------------------------------------------------------------------


@app.websocket("/ws/sessions")
async def ws_sessions(ws: WebSocket):
    await ws.accept()
    try:
        while True:
            snap = state.service.snapshot()
            await ws.send_json(jsonable_encoder(dataclasses.asdict(snap)))
            await asyncio.sleep(2)
    except WebSocketDisconnect:
        pass


@app.websocket("/ws/scripts")
async def ws_scripts(ws: WebSocket):
    await ws.accept()
    try:
        while True:
            await ws.send_json(_script_list())
            await asyncio.sleep(2)
    except WebSocketDisconnect:
        pass


@app.websocket("/ws/stats")
async def ws_stats(ws: WebSocket):
    await ws.accept()
    try:
        while True:
            await ws.send_json(dataclasses.asdict(state.system_monitor.read()))
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        pass


@app.websocket("/ws/logs")
async def ws_logs(ws: WebSocket):
    await ws.accept()
    for entry in list(state.log_entries):
        await ws.send_json(entry)
    queue: asyncio.Queue = asyncio.Queue()
    state.log_listeners.add(queue)
    try:
        while True:
            entry = await queue.get()
            await ws.send_json(entry)
    except WebSocketDisconnect:
        pass
    finally:
        state.log_listeners.discard(queue)


# --- Static frontend (built React app), if present --------------------------------------
#
# Mounted at /assets rather than "/" so a catch-all route can still serve index.html for
# client-side routes like /scripts on a hard refresh (a Mount at "/" would intercept everything).

_DIST = Path(__file__).resolve().parents[3] / "web" / "dist"
if _DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=str(_DIST / "assets")), name="frontend-assets")

    @app.get("/{full_path:path}")
    def spa_fallback(full_path: str):
        candidate = _DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_DIST / "index.html")
else:
    logger.info(f"No built frontend at {_DIST}; run `npm run build` in web/ to serve it from here.")
