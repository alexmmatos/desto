import sys
from collections import deque

from loguru import logger
from nicegui import ui

from desto.app.auth import get_auth_config, is_loopback, setup_auth
from desto.app.sessions import TmuxManager
from desto.app.ui import UserInterfaceManager
from desto.config import config as ui_settings
from desto.core.auth import port_is_free
from desto.core.formatting import session_event_message
from desto.core.session_metrics import start_background_sampler

# Dashboard timers, each running only as often as its data changes:
#   - fast (1s): system stats, live durations, pending Redis events, system log panel
#   - sessions (2s): sessions table, rebuilt only when the data actually changed
#   - scheduler (5s): fallback runner for overdue scheduled jobs
FAST_INTERVAL = 1.0
SESSIONS_INTERVAL = 2.0
SCHEDULER_INTERVAL = 5.0


class DashboardState:
    """Timers and queued Redis events for one browser tab's dashboard."""

    def __init__(self) -> None:
        self.timers = []
        # Redis pub/sub events arrive on a background thread; they are queued here and handled
        # on the UI timer, where it is safe to touch UI elements.
        self.pending_updates = deque()


def run_fast_updates(um: UserInterfaceManager, tm: TmuxManager, state: DashboardState) -> None:
    um.update_ui_system_info()
    tm.dashboard.tick_live_durations()
    process_pending_updates(um, state)
    um.refresh_log_display()


def _update_sessions_and_kpis(um: UserInterfaceManager, tm: TmuxManager) -> None:
    tm.dashboard.update_sessions_status(force=False)
    um.dashboard_page.refresh()
    um.scripts_overview.refresh()


def _create_timers(um: UserInterfaceManager, tm: TmuxManager, state: DashboardState) -> None:
    state.timers.extend(
        [
            ui.timer(FAST_INTERVAL, lambda: run_fast_updates(um, tm, state)),
            ui.timer(SESSIONS_INTERVAL, lambda: _update_sessions_and_kpis(um, tm)),
            ui.timer(SCHEDULER_INTERVAL, tm.check_and_run_scheduled_jobs),
        ]
    )


def pause_global_timer(state: DashboardState):
    """Pauses the periodic updates."""
    for timer in state.timers:
        timer.deactivate()


def resume_global_timer(um: UserInterfaceManager, tm: TmuxManager, state: DashboardState):
    """Resumes the periodic updates."""
    if state.timers:
        for timer in state.timers:
            timer.activate()
    else:
        _create_timers(um, tm, state)


def handle_instant_update(state: DashboardState, update_data):
    """Called from the Redis pub/sub thread: queue the event for the UI timer."""
    state.pending_updates.append(update_data)


def process_pending_updates(um: UserInterfaceManager, state: DashboardState) -> None:
    """Show notifications for queued Redis events and refresh the sessions table once."""
    if not state.pending_updates:
        return
    while state.pending_updates:
        event = session_event_message(state.pending_updates.popleft())
        if event:
            ui.notification(event[0], type=event[1])
            um.dashboard_page.push_activity(event[0], event[1])
    um.tmux_manager.dashboard.update_sessions_status(force=False)


def build_dashboard(show_logout: bool) -> None:
    """Build the dashboard page for one browser tab. Visual theme is applied inside UserInterfaceManager.build_ui."""
    state = DashboardState()
    tm = TmuxManager(ui, logger)
    um = UserInterfaceManager(ui, ui_settings, tm, desto_manager=tm.desto_manager)

    def _log_sink(message):
        record = message.record
        um.log_section.update_log_messages(
            {"time": record["time"].strftime("%H:%M:%S"), "level": record["level"].name, "text": record["message"]}
        )

    log_sink_id = logger.add(_log_sink, format="{message}", level="INFO")
    # Stop sending log lines to this tab's log panel once the tab is gone.
    ui.context.client.on_delete(lambda: logger.remove(log_sink_id))

    # Set up real-time updates using TmuxManager's Redis client
    if tm.pubsub:
        tm.pubsub.subscribe_to_session_updates(lambda update: handle_instant_update(state, update))
        logger.info("Redis pub/sub enabled for real-time updates")
    else:
        logger.warning("Redis pub/sub not available")

    um.build_ui(show_logout=show_logout)

    _create_timers(um, tm, state)

    # Pass pause and resume functions to TmuxManager
    tm.pause_updates = lambda: pause_global_timer(state)
    tm.resume_updates = lambda: resume_global_timer(um, tm, state)


def main():
    cfg = get_auth_config()

    if not port_is_free(cfg.host, cfg.port):
        logger.error(
            f"Port {cfg.port} on {cfg.host} is already in use, so the dashboard can't start.\n"
            f"Is desto already running? Open http://localhost:{cfg.port} to check, or stop it first "
            "(for Docker, run 'docker compose down' in the desto folder).\n"
            f"To run on another port instead: DESTO_PORT={cfg.port + 1} desto"
        )
        sys.exit(1)

    setup_auth(cfg.password)
    if not is_loopback(cfg.host) and not cfg.password:
        logger.warning(
            f"desto dashboard is reachable on {cfg.host}:{cfg.port} without a password.\n"
            "Anyone who can reach this address can run commands on this machine.\n"
            "Set DESTO_PASSWORD to require a login, or set DESTO_HOST=127.0.0.1 to keep the dashboard local."
        )
    logger.info(f"Serving the desto dashboard at http://{cfg.host}:{cfg.port}")
    start_background_sampler()

    # The dashboard is built in a root function rather than at module level: NiceGUI 3 does not
    # allow global-scope UI next to ui.page routes, and the login page is one of those.
    ui.run(
        lambda: build_dashboard(show_logout=bool(cfg.password)),
        title="desto dashboard",
        host=cfg.host,
        port=cfg.port,
        reload=False,
        show=False,
        binding_refresh_interval=0.1,
        storage_secret=cfg.storage_secret,
    )


if __name__ in {"__main__", "__mp_main__"}:
    main()
