"""Windowed schedules: a script restarts at a fixed interval, but only within a time-of-day
window on chosen weekdays (e.g. every 30 minutes, 08:00-17:00, Monday-Friday), and whatever
is still running gets stopped the moment the window ends.

Unlike the `at`-based schedules in scheduled_jobs.py, this needs no `at`/`cron` support: a
schedule is just a Redis hash, and a background tick (DestoService.check_windowed_schedules,
called periodically - see desto.api.state) decides whether to start or stop a session each
time it runs. Good enough for business-hours-style schedules; not meant for second-accuracy.
"""

import shlex
import uuid
from datetime import datetime
from datetime import time as dtime
from typing import List, Optional

from desto.store.client import DestoRedisClient

WINDOWED_PREFIX = "desto:windowed:"
WEEKDAY_LABELS = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")


def parse_time(value: str) -> dtime:
    hour, minute = value.split(":")
    return dtime(int(hour), int(minute))


def is_in_window(now: datetime, weekdays: List[int], start: dtime, end: dtime) -> bool:
    """True if `now` falls on one of `weekdays` (Monday=0) and within [start, end)."""
    if now.weekday() not in weekdays:
        return False
    current = now.time()
    if start <= end:
        return start <= current < end
    return current >= start or current < end  # window crosses midnight


class WindowedScheduleManager:
    """Create, list, update and delete windowed schedules, stored one Redis hash each."""

    def __init__(self, redis_client: DestoRedisClient):
        self.redis = redis_client.redis

    def create(
        self,
        name: str,
        session_prefix: str,
        script_paths: List[str],
        arguments: str,
        weekdays: List[int],
        start_time: str,
        end_time: str,
        interval_minutes: int,
    ) -> str:
        if interval_minutes < 1:
            raise ValueError("O intervalo precisa ser de pelo menos 1 minuto.")
        if not weekdays:
            raise ValueError("Selecione ao menos um dia da semana.")
        parse_time(start_time)
        parse_time(end_time)

        schedule_id = uuid.uuid4().hex[:12]
        schedule = {
            "id": schedule_id,
            "name": name,
            "session_prefix": session_prefix,
            "script_path": shlex.join(script_paths),
            "arguments": arguments,
            "weekdays": ",".join(str(w) for w in sorted(set(weekdays))),
            "start_time": start_time,
            "end_time": end_time,
            "interval_minutes": str(interval_minutes),
            "enabled": "1",
            "created_at": datetime.now().isoformat(),
            "current_session_name": "",
            "last_started_at": "",
            "run_count": "0",
        }
        self.redis.hset(self._key(schedule_id), mapping=schedule)
        return schedule_id

    def list(self) -> List[dict]:
        schedules = []
        for key in self.redis.scan_iter(match=f"{WINDOWED_PREFIX}*"):
            schedule = self.redis.hgetall(key)
            if schedule:
                schedules.append(schedule)
        return sorted(schedules, key=lambda s: s.get("name", ""))

    def get(self, schedule_id: str) -> Optional[dict]:
        schedule = self.redis.hgetall(self._key(schedule_id))
        return schedule or None

    def update(self, schedule_id: str, **fields) -> None:
        self.redis.hset(self._key(schedule_id), mapping={k: str(v) for k, v in fields.items()})

    def record_start(self, schedule_id: str, session_name: str, started_at: datetime) -> None:
        self.redis.hset(
            self._key(schedule_id),
            mapping={"current_session_name": session_name, "last_started_at": started_at.isoformat()},
        )
        self.redis.hincrby(self._key(schedule_id), "run_count", 1)

    def delete(self, schedule_id: str) -> bool:
        return bool(self.redis.delete(self._key(schedule_id)))

    @staticmethod
    def _key(schedule_id: str) -> str:
        return f"{WINDOWED_PREFIX}{schedule_id}"
