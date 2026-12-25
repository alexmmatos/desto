"""Scripts overview: one card per script file in the scripts directory.

Desto tracks executions as tmux sessions, not as a per-script registry, so each card is built
by matching the script's filename against the command of every known session - real data, no
separate script database to keep in sync.
"""

from pathlib import Path

from nicegui import ui

from desto.core import scripts
from desto.core.formatting import metrics_key, usage_cells
from desto.core.secrets import GLOBAL_SCOPE

_STATUS = {
    "running": ("warning", "Em execução"),
    "finished": ("positive", "Parado"),
    "failed": ("negative", "Falhou"),
    "never": ("grey", "Nunca executado"),
}


class ScriptsOverview:
    """Cards for every script file: status, CPU/memory when running, execute/stop/restart/details."""

    def __init__(self, ui_manager):
        self.ui_manager = ui_manager
        self.container = None

    def build(self):
        with ui.row().classes("w-full justify-between items-center mb-2"):
            ui.label("Scripts Registrados").classes("text-sm font-bold uppercase tracking-wider text-slate-500")
            ui.button(icon="refresh", on_click=self.refresh).props("flat round dense color=primary")
        self.container = ui.column().classes("w-full")
        self.refresh()

    def refresh(self):
        if self.container is None:
            return
        self.container.clear()
        tm = self.ui_manager.tmux_manager
        script_files = self.ui_manager.get_script_files()
        with self.container:
            if not script_files:
                ui.label("Nenhum script encontrado na pasta configurada.").classes(
                    "text-sm text-slate-500 italic py-4"
                )
                return
            snapshot = tm.snapshot()
            with ui.grid(columns="repeat(auto-fill, minmax(300px, 1fr))").classes("w-full gap-4"):
                for filename in script_files:
                    self._render_card(filename, snapshot.rows, snapshot.usage)

    @staticmethod
    def _matches(filename, rows):
        """Sessions whose recorded command ran this script file, newest first (rows are already ordered so)."""
        return [r for r in rows if filename in (r.command or "")]

    def _render_card(self, filename, rows, usage):
        tm = self.ui_manager.tmux_manager
        matches = self._matches(filename, rows)
        running = next((r for r in matches if r.tmux_active), None)
        latest = running or (matches[0] if matches else None)
        status_key = "running" if running else (latest.category if latest else "never")
        color, label = _STATUS.get(status_key, _STATUS["never"])

        with ui.card().classes("p-4"):
            with ui.column().classes("w-full gap-2"):
                with ui.row().classes("w-full justify-between items-start"):
                    with ui.row().classes("items-center gap-2 min-w-0"):
                        ui.label(scripts.script_icon(scripts.script_type(filename)))
                        ui.label(filename).classes("font-semibold text-white truncate")
                    ui.badge(label, color=color).props("outline")

                ui.label(str(tm.SCRIPTS_DIR / filename)).classes(
                    "text-xs font-mono text-slate-500 truncate w-full"
                )

                if running:
                    key = metrics_key(running.name, running.session)
                    cpu, mem = usage_cells(usage.get(key))
                    ui.label(f"CPU {cpu or '–'} · Mem {mem or '–'} · sessão {running.name}").classes(
                        "text-xs text-slate-400"
                    )
                elif matches:
                    ui.label(f"{len(matches)} execução(ões) · última: {latest.name}").classes(
                        "text-xs text-slate-400"
                    )

                with ui.row().classes("w-full gap-2 mt-1"):
                    if running:
                        ui.button(
                            "Parar",
                            icon="stop",
                            on_click=lambda n=running.name: tm.dialogs.confirm_kill_session(n),
                        ).props("flat dense color=negative")
                    else:
                        ui.button(
                            "Executar", icon="play_arrow", on_click=lambda f=filename: self._run(f)
                        ).props("unelevated dense color=positive")
                        if latest and latest.command:
                            ui.button(
                                "Reiniciar",
                                icon="replay",
                                on_click=lambda n=latest.name, c=latest.command: self._restart(n, c),
                            ).props("flat dense color=primary")
                    ui.button(
                        "Detalhes",
                        icon="info",
                        on_click=lambda f=filename, m=matches: self._open_details(f, m, usage),
                    ).props("flat dense color=secondary")

    def _run(self, filename):
        tm = self.ui_manager.tmux_manager
        base = Path(filename).stem[:15] or "script"
        session_name = tm.get_unique_session_name(base)
        command = scripts.launch_command(tm.SCRIPTS_DIR / filename, "", self.ui_manager.python_executable)
        env = tm.secrets_store.env_for_script(filename)
        tm.start_tmux_session(session_name, command, env=env)
        self.refresh()

    def _restart(self, session_name, command):
        self.ui_manager.tmux_manager.rerun_session(session_name, command)
        self.refresh()

    def _open_details(self, filename, matches, usage):
        tm = self.ui_manager.tmux_manager
        running = next((r for r in matches if r.tmux_active), None)
        tm.pause()

        def close_dialog():
            dialog.close()
            tm.resume()

        with ui.dialog() as dialog, ui.card().style("min-width: 560px; max-width: 90vw;").classes("p-6"):
            latest = running or (matches[0] if matches else None)
            status_key = "running" if running else (latest.category if latest else "never")
            color, label = _STATUS.get(status_key, _STATUS["never"])
            with ui.row().classes("w-full justify-between items-center mb-2"):
                ui.label(filename).classes("text-lg font-bold text-white")
                ui.badge(label, color=color).props("outline")

            ui.label("Processo").classes("text-xs uppercase tracking-wider text-slate-500 mt-2")
            if running:
                key = metrics_key(running.name, running.session)
                cpu, mem = usage_cells(usage.get(key))
                ui.label(f"Sessão tmux: {running.name} · CPU {cpu or '–'} · Mem {mem or '–'}").classes(
                    "text-sm text-slate-300"
                )
            else:
                ui.label("Nenhum processo em execução para este script.").classes("text-sm text-slate-400")

            ui.label("Secrets associadas").classes("text-xs uppercase tracking-wider text-slate-500 mt-4")
            store = tm.secrets_store
            names = [s["name"] for s in store.list_secrets(GLOBAL_SCOPE)] + [
                s["name"] for s in store.list_secrets(filename)
            ]
            if names:
                ui.label(", ".join(names)).classes("text-sm text-slate-300 font-mono")
            else:
                ui.label("Nenhuma secret associada (global ou deste script).").classes("text-sm text-slate-400")

            ui.label(f"Histórico de execução ({len(matches)})").classes(
                "text-xs uppercase tracking-wider text-slate-500 mt-4"
            )
            if matches:
                with ui.column().classes("w-full gap-1 max-h-48 overflow-auto"):
                    for row in matches[:15]:
                        with ui.row().classes("w-full justify-between items-center text-xs"):
                            ui.label(row.name).classes("font-mono text-slate-300")
                            ui.badge(row.label, color=row.color).props("outline dense")
                            ui.button(
                                icon="article",
                                on_click=lambda n=row.name: tm.dialogs.view_log(n, ui),
                            ).props("flat dense round color=primary")
            else:
                ui.label("Este script ainda não foi executado.").classes("text-sm text-slate-400")

            with ui.row().classes("w-full justify-end mt-6"):
                ui.button("Fechar", on_click=close_dialog).props("flat color=primary")
        dialog.open()
