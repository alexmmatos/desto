"""Tests for windowed schedules: "every N minutes, 08:00-17:00, Mon-Fri" style scheduling."""

from datetime import datetime, timedelta
from datetime import time as dtime
from unittest.mock import MagicMock, patch

import pytest

from desto.core.scheduled_jobs import ScheduleError
from desto.core.service import DestoService
from desto.core.windowed_schedules import WINDOWED_PREFIX, WindowedScheduleManager, is_in_window, parse_time
from desto.store.client import DestoRedisClient

MONDAY = datetime(2026, 1, 5, 12, 0)  # a known Monday
assert MONDAY.weekday() == 0
WEEKDAYS_MON_FRI = [0, 1, 2, 3, 4]


class TestIsInWindow:
    def test_inside_window_on_an_allowed_weekday(self):
        now = MONDAY.replace(hour=10, minute=0)
        assert is_in_window(now, WEEKDAYS_MON_FRI, dtime(8, 0), dtime(17, 0)) is True

    def test_before_window_start(self):
        now = MONDAY.replace(hour=7, minute=59)
        assert is_in_window(now, WEEKDAYS_MON_FRI, dtime(8, 0), dtime(17, 0)) is False

    def test_at_window_end_is_excluded(self):
        now = MONDAY.replace(hour=17, minute=0)
        assert is_in_window(now, WEEKDAYS_MON_FRI, dtime(8, 0), dtime(17, 0)) is False

    def test_disallowed_weekday(self):
        saturday = MONDAY + timedelta(days=5)
        now = saturday.replace(hour=10, minute=0)
        assert is_in_window(now, WEEKDAYS_MON_FRI, dtime(8, 0), dtime(17, 0)) is False

    def test_window_crossing_midnight(self):
        assert is_in_window(MONDAY.replace(hour=23, minute=0), [0], dtime(22, 0), dtime(6, 0)) is True
        assert is_in_window(MONDAY.replace(hour=3, minute=0), [0], dtime(22, 0), dtime(6, 0)) is True
        assert is_in_window(MONDAY.replace(hour=12, minute=0), [0], dtime(22, 0), dtime(6, 0)) is False


def test_parse_time():
    assert parse_time("08:30") == dtime(8, 30)


class TestWindowedScheduleManager:
    @pytest.fixture
    def manager(self):
        client = DestoRedisClient()
        manager = WindowedScheduleManager(client)
        yield manager
        for key in client.redis.scan_iter(match=f"{WINDOWED_PREFIX}*"):
            client.redis.delete(key)

    def test_create_and_get_round_trip(self, manager):
        schedule_id = manager.create(
            name="business hours",
            session_prefix="biz",
            script_paths=["/scripts/a.sh"],
            arguments=".",
            weekdays=WEEKDAYS_MON_FRI,
            start_time="08:00",
            end_time="17:00",
            interval_minutes=30,
        )
        schedule = manager.get(schedule_id)
        assert schedule["name"] == "business hours"
        assert schedule["weekdays"] == "0,1,2,3,4"
        assert schedule["enabled"] == "1"
        assert schedule["current_session_name"] == ""

    def test_rejects_empty_weekdays(self, manager):
        with pytest.raises(ValueError):
            manager.create(
                name="x",
                session_prefix="x",
                script_paths=["/a.sh"],
                arguments=".",
                weekdays=[],
                start_time="08:00",
                end_time="17:00",
                interval_minutes=30,
            )

    def test_rejects_sub_minute_interval(self, manager):
        with pytest.raises(ValueError):
            manager.create(
                name="x",
                session_prefix="x",
                script_paths=["/a.sh"],
                arguments=".",
                weekdays=[0],
                start_time="08:00",
                end_time="17:00",
                interval_minutes=0,
            )

    def test_delete_removes_it(self, manager):
        schedule_id = manager.create(
            name="x",
            session_prefix="x",
            script_paths=["/a.sh"],
            arguments=".",
            weekdays=[0],
            start_time="08:00",
            end_time="17:00",
            interval_minutes=30,
        )
        assert manager.delete(schedule_id) is True
        assert manager.get(schedule_id) is None

    def test_record_start_sets_session_and_bumps_run_count(self, manager):
        schedule_id = manager.create(
            name="x",
            session_prefix="x",
            script_paths=["/a.sh"],
            arguments=".",
            weekdays=[0],
            start_time="08:00",
            end_time="17:00",
            interval_minutes=30,
        )
        manager.record_start(schedule_id, "x-20260105-0800", MONDAY)
        schedule = manager.get(schedule_id)
        assert schedule["current_session_name"] == "x-20260105-0800"
        assert schedule["run_count"] == "1"


@pytest.fixture
def service(tmp_path):
    with (
        patch("desto.core.service.DestoRedisClient"),
        patch("desto.core.service.DestoManager"),
        patch("desto.core.service.SessionPubSub"),
    ):
        svc = DestoService(log_dir=tmp_path / "logs", scripts_dir=tmp_path, notifier=MagicMock())
    return svc


def _schedule(**overrides):
    schedule = {
        "id": "sched1",
        "name": "business hours",
        "session_prefix": "biz",
        "script_path": "/scripts/a.sh",
        "arguments": ".",
        "weekdays": "0,1,2,3,4",
        "start_time": "08:00",
        "end_time": "17:00",
        "interval_minutes": "30",
        "enabled": "1",
        "current_session_name": "",
        "last_started_at": "",
    }
    schedule.update(overrides)
    return schedule


@pytest.fixture
def manager_patch():
    with patch("desto.core.scheduled_jobs.WindowedScheduleManager") as manager_cls:
        yield manager_cls.return_value


class TestCheckWindowedSchedules:
    def test_outside_window_stops_a_running_session(self, service, manager_patch):
        manager_patch.list.return_value = [_schedule(current_session_name="biz-20260105-0800")]
        with (
            patch.object(service, "is_tmux_session_active", return_value=True) as is_active,
            patch.object(service, "kill_session") as kill_session,
            patch.object(service, "start_tmux_session") as start_session,
        ):
            with patch("desto.core.scheduled_jobs.datetime") as dt:
                dt.now.return_value = MONDAY.replace(hour=18, minute=0)  # after 17:00
                dt.fromisoformat = datetime.fromisoformat
                service.check_windowed_schedules()
        is_active.assert_called_once_with("biz-20260105-0800")
        kill_session.assert_called_once_with("biz-20260105-0800")
        start_session.assert_not_called()
        manager_patch.update.assert_called_once_with("sched1", current_session_name="")

    def test_in_window_with_nothing_running_starts_a_session(self, service, manager_patch):
        manager_patch.list.return_value = [_schedule()]
        with (
            patch.object(service, "is_tmux_session_active", return_value=False),
            patch.object(service, "start_tmux_session", return_value=True) as start_session,
            patch.object(service, "get_unique_session_name", side_effect=lambda n: n),
        ):
            with patch("desto.core.scheduled_jobs.datetime") as dt:
                dt.now.return_value = MONDAY.replace(hour=10, minute=0)
                dt.fromisoformat = datetime.fromisoformat
                service.check_windowed_schedules()
        start_session.assert_called_once()
        manager_patch.record_start.assert_called_once()

    def test_in_window_but_still_running_does_not_start_a_second_session(self, service, manager_patch):
        manager_patch.list.return_value = [_schedule(current_session_name="biz-20260105-0930")]
        with (
            patch.object(service, "is_tmux_session_active", return_value=True),
            patch.object(service, "start_tmux_session") as start_session,
        ):
            with patch("desto.core.scheduled_jobs.datetime") as dt:
                dt.now.return_value = MONDAY.replace(hour=10, minute=0)
                dt.fromisoformat = datetime.fromisoformat
                service.check_windowed_schedules()
        start_session.assert_not_called()

    def test_in_window_but_interval_not_elapsed_does_not_start(self, service, manager_patch):
        last_started = MONDAY.replace(hour=9, minute=45).isoformat()
        manager_patch.list.return_value = [_schedule(last_started_at=last_started)]
        with (
            patch.object(service, "is_tmux_session_active", return_value=False),
            patch.object(service, "start_tmux_session") as start_session,
        ):
            with patch("desto.core.scheduled_jobs.datetime") as dt:
                dt.now.return_value = MONDAY.replace(hour=10, minute=0)  # only 15 min since last start
                dt.fromisoformat = datetime.fromisoformat
                service.check_windowed_schedules()
        start_session.assert_not_called()

    def test_disabled_schedule_is_skipped_entirely(self, service, manager_patch):
        manager_patch.list.return_value = [_schedule(enabled="0", current_session_name="biz-x")]
        with (
            patch.object(service, "is_tmux_session_active") as is_active,
            patch.object(service, "start_tmux_session") as start_session,
        ):
            service.check_windowed_schedules()
        is_active.assert_not_called()
        start_session.assert_not_called()


def test_create_windowed_schedule_wraps_value_errors(service):
    with patch("desto.core.scheduled_jobs.WindowedScheduleManager") as manager_cls:
        manager_cls.return_value.create.side_effect = ValueError("bad input")
        with pytest.raises(ScheduleError):
            service.create_windowed_schedule("x", "x", ["/a.sh"], ".", [0], "08:00", "17:00", 30)
