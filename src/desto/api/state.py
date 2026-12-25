"""Process-wide state for the API: one DestoService, one SystemMonitor, a log ring buffer.

Single-user localhost tool, same as the NiceGUI app - no per-client state needed.
"""

import json
import os
import threading
import time
from collections import deque
from pathlib import Path

from loguru import logger

from desto.config import config as ui_settings
from desto.core.service import DestoService
from desto.core.session_metrics import start_background_sampler
from desto.core.system_stats import SystemMonitor

CONFIG_PATH = Path.home() / ".desto_config.json"

WINDOWED_SCHEDULE_CHECK_INTERVAL = 20  # seconds; windowed schedules don't need `at`'s precision

service = DestoService()
system_monitor = SystemMonitor()
start_background_sampler()


def _windowed_schedule_loop() -> None:
    while True:
        try:
            service.check_windowed_schedules()
        except Exception:
            logger.exception("Windowed schedule check failed")
        time.sleep(WINDOWED_SCHEDULE_CHECK_INTERVAL)


threading.Thread(target=_windowed_schedule_loop, daemon=True).start()

chain_queue: list[tuple[str, str]] = []  # (script_path, arguments)

LOG_MAX_ENTRIES = 500
log_entries: deque[dict] = deque(maxlen=LOG_MAX_ENTRIES)
log_listeners: set = set()  # asyncio.Queue instances, one per connected WS client


def _load_persisted_config() -> None:
    if not CONFIG_PATH.exists():
        return
    try:
        data = json.loads(CONFIG_PATH.read_text())
    except Exception:
        logger.warning(f"Could not read {CONFIG_PATH}, ignoring")
        return
    python_executable = data.get("python_executable")
    if python_executable:
        ui_settings.setdefault("script_settings", {})["python_executable"] = python_executable
    api_key = data.get("pushbullet_api_key")
    if api_key:
        os.environ.setdefault("DESTO_PUSHBULLET_API_KEY", api_key)


def save_persisted_config(python_executable: str, pushbullet_api_key: str) -> None:
    ui_settings.setdefault("script_settings", {})["python_executable"] = python_executable
    os.environ["DESTO_PUSHBULLET_API_KEY"] = pushbullet_api_key
    CONFIG_PATH.write_text(json.dumps({"pushbullet_api_key": pushbullet_api_key, "python_executable": python_executable}))


def pushbullet_api_key() -> str:
    return os.environ.get("DESTO_PUSHBULLET_API_KEY", "")


_load_persisted_config()


def _log_sink(message) -> None:
    record = message.record
    entry = {
        "time": record["time"].strftime("%H:%M:%S"),
        "level": record["level"].name,
        "text": record["message"],
    }
    log_entries.append(entry)
    for q in list(log_listeners):
        q.put_nowait(entry)


logger.add(_log_sink, format="{message}", level="INFO")
