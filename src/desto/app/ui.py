import os
from pathlib import Path

from loguru import logger
from nicegui import ui

from desto import __version__
from desto.core import scripts
from desto.core.system_stats import SystemMonitor

from . import theme
from .auth import logout
from .dashboard_page import DashboardPage
from .favorites_ui import FavoritesTab
from .schedule_ui import ScheduleDialog
from .scripts_page import ScriptsOverview
from .secrets_page import SecretsPage
from .sqlite_ui import SQLiteHistoryTab
from .ui_elements import LogSection, NewScriptTab, ScriptManagerTab, SettingsPanel, SystemStatsPanel

_NAV_ITEMS = [
    ("dashboard", "Dashboard", "dashboard"),
    ("scripts", "Scripts", "terminal"),
    ("secrets", "Secrets", "vpn_key"),
    ("logs", "Logs", "article"),
    ("history", "Histórico", "history"),
    ("settings", "Configurações", "settings"),
]


class UserInterfaceManager:
    def __init__(self, ui, ui_settings, tmux_manager, desto_manager=None):
        from nicegui import ui as nicegui_ui

        self.nicegui_ui = nicegui_ui
        self._dark_mode = self.nicegui_ui.dark_mode()  # Create ONCE
        self.ui_settings = ui_settings
        self.ui = ui
        self.desto_manager = desto_manager
        self.tmux_manager = tmux_manager
        self.stats_panel = SystemStatsPanel(ui_settings)
        self.system_monitor = SystemMonitor()
        self.dashboard_page = DashboardPage(self)
        self.scripts_overview = ScriptsOverview(self)
        self.secrets_page = SecretsPage(self)
        self.new_script_tab = NewScriptTab(tmux_manager, self)
        self.schedule_dialog = ScheduleDialog(tmux_manager, self)
        self.log_section = LogSection()
        self.script_manager_tab = ScriptManagerTab(self)
        self.favorites_tab = FavoritesTab(self, desto_manager) if desto_manager else None
        self.sqlite_history_tab = (
            SQLiteHistoryTab(self, desto_manager)
            if desto_manager
            and getattr(desto_manager, "sqlite_store", None)
            and getattr(desto_manager.sqlite_store, "enabled", False)
            else None
        )
        self.script_path_select = None  # Reference to the script select component
        self.session_name_input = None  # Reference to session name input
        self.arguments_input = None  # Reference to arguments input
        self.script_preview_editor = None  # Reference to script preview editor
        self.ignore_next_edit = False
        self.chain_queue = []  # List of (script_path, arguments)

    def get_script_files(self):
        """Return a list of script filenames in the scripts directory."""
        extensions = self.ui_settings.get("script_settings", {}).get("supported_extensions", scripts.DEFAULT_EXTENSIONS)
        return scripts.list_scripts(self.tmux_manager.SCRIPTS_DIR, extensions)

    get_script_type = staticmethod(scripts.script_type)
    get_script_icon = staticmethod(scripts.script_icon)
    is_valid_script_name = staticmethod(scripts.is_valid_name)

    @property
    def python_executable(self):
        return self.ui_settings.get("script_settings", {}).get("python_executable", "python3")

    def build_execution_command(self, script_path, arguments):
        """Build the appropriate execution command based on script type."""
        return scripts.build_execution_command(script_path, arguments, self.python_executable)

    def refresh_script_list(self):
        script_files = self.get_script_files()
        if self.script_path_select:
            # Check if icons should be shown
            show_icons = self.ui_settings.get("script_settings", {}).get("show_script_type_icons", True)

            if show_icons and script_files:
                # Create options with icons
                script_options = []
                for script_file in script_files:
                    script_type = self.get_script_type(script_file)
                    icon = self.get_script_icon(script_type)
                    script_options.append(f"{icon} {script_file}")

                self.script_path_select.options = script_options
                self.script_path_select.value = script_options[0] if script_options else "No scripts found"
            else:
                # Use plain filenames
                self.script_path_select.options = script_files if script_files else ["No scripts found"]
                self.script_path_select.value = script_files[0] if script_files else "No scripts found"

            if not script_files:
                msg = f"No script files found in {self.tmux_manager.SCRIPTS_DIR}. Select a different directory or add scripts."
                logger.warning(msg)
                ui.notification(msg, type="warning")

    def extract_script_filename(self, display_value):
        """Extract the actual filename from the display value (which might include an icon)."""
        if not display_value or display_value == "No scripts found":
            return display_value

        # If the value starts with an emoji (icon), extract the filename part
        if display_value and len(display_value) > 2 and display_value[1] == " ":
            return display_value[2:]  # Skip the icon and space

        return display_value  # Return as-is if no icon

    def build_ui(self, show_logout: bool = False):
        theme.apply(ui)
        self._dark_mode.enable()
        if self.new_script_tab.code_editor:
            self.new_script_tab.code_editor.theme = "vscodeDark"
        if self.script_manager_tab.script_preview_editor:
            self.script_manager_tab.script_preview_editor.theme = "vscodeDark"

        with ui.row().classes("w-full no-wrap").style(f"min-height: 100vh; background: {theme.PALETTE['background']};"):
            tabs = self._build_sidebar(show_logout)
            self._build_content(tabs)

    def _build_sidebar(self, show_logout: bool):
        """The left navigation sidebar: brand, section tabs and a status footer. Returns the tabs element."""
        with ui.column().classes("bg-dark justify-between shrink-0 no-wrap").style(
            "width: 260px; min-height: 100vh;"
        ):
            with ui.column().classes("w-full gap-1 p-4"):
                with ui.row().classes("items-center gap-2 px-2 py-3 mb-2"):
                    ui.icon("terminal", color="primary").classes("text-2xl")
                    ui.label("Script Manager").classes("text-white font-medium text-base tracking-tight")

                with ui.tabs().props("vertical dense no-caps indicator-color=primary active-color=primary").classes(
                    "w-full"
                ) as tabs:
                    for key, label, icon in _NAV_ITEMS:
                        ui.tab(key, label=label, icon=icon)

            with ui.column().classes("w-full gap-2 p-4").style("border-top: 1px solid rgba(255,255,255,0.12)"):
                with ui.row().classes("items-center gap-2"):
                    ui.element("div").classes("w-2 h-2 rounded-full bg-emerald-500")
                    ui.label("Sistema operacional").classes("text-xs text-slate-400")
                ui.label(f"Python Script Manager v{__version__}").classes("text-[10px] text-slate-500")
                if show_logout:
                    ui.button("Sair", icon="logout", on_click=logout).props(
                        "flat dense align=left color=grey-5"
                    ).classes("w-full justify-start mt-1")
        return tabs

    def _build_content(self, tabs):
        """The right-hand content area: one panel per sidebar section."""
        with ui.column().classes("flex-grow").style("min-height: 100vh; max-height: 100vh; overflow-y: auto;"):
            with ui.tab_panels(tabs, value="dashboard").props("vertical").classes(
                "w-full bg-transparent"
            ).style("min-height: 100vh;"):
                with ui.tab_panel("dashboard").classes("p-8"):
                    self.dashboard_page.build()

                with ui.tab_panel("scripts").classes("p-8"):
                    self._build_scripts_section()

                with ui.tab_panel("secrets").classes("p-8"):
                    self._build_secrets_section()

                with ui.tab_panel("logs").classes("p-8"):
                    self.log_section.build()

                with ui.tab_panel("history").classes("p-8"):
                    self._build_history_section()

                with ui.tab_panel("settings").classes("p-8"):
                    self.settings_panel = SettingsPanel(self.tmux_manager, self)
                    self.settings_panel.build()

    def _build_scripts_section(self):
        with ui.column().classes("w-full gap-6"):
            self.scripts_overview.build()

            with ui.tabs() as sub_tabs:
                ui.tab("run", label="Executar", icon="rocket_launch")
                ui.tab("new", label="Novo Script", icon="add")
                fav_tab = ui.tab("favorites", label="Favoritos", icon="star") if self.favorites_tab else None

            with ui.tab_panels(sub_tabs, value="run").classes("w-full bg-transparent"):
                with ui.tab_panel("run"):
                    self.script_manager_tab.build()
                with ui.tab_panel("new"):
                    self.new_script_tab.build()
                if fav_tab:
                    with ui.tab_panel("favorites"):
                        self.favorites_tab.build()

            with ui.column().classes("w-full gap-4"):
                with ui.row().classes("w-full justify-between items-end"):
                    ui.label("Chain Queue").classes("text-sm font-bold uppercase tracking-wider text-slate-500")
                    with ui.row().classes("gap-2"):
                        ui.button("Clear Chain", icon="clear_all", on_click=self.clear_chain_queue).props(
                            "flat color=warning dense"
                        )
                        ui.button(
                            "Encerrar Tudo",
                            icon="delete_forever",
                            on_click=self.tmux_manager.dialogs.confirm_kill_all_sessions,
                        ).props("flat color=negative dense")

                with ui.card().classes("w-full p-4 min-h-[60px]"):
                    self.chain_queue_display = ui.column().classes("w-full gap-2")
                self.refresh_chain_queue_display()

            ui.label("Processos").classes("text-sm font-bold uppercase tracking-wider text-slate-500")
            sessions_container = ui.column().classes("w-full gap-4")
            self.tmux_manager.dashboard.relocate(sessions_container)
            self.tmux_manager.dashboard.update_sessions_status(force=True)

    def _build_secrets_section(self):
        self.secrets_page.build()

    def _build_history_section(self):
        if self.sqlite_history_tab:
            self.sqlite_history_tab.build()
            return
        with ui.card().classes("p-6"):
            ui.icon("info", color="primary").classes("text-3xl mb-2")
            ui.label("Histórico de longo prazo desligado.").classes("text-base font-semibold text-white")
            ui.label(
                "Defina SQLITE_ENABLED=true (e opcionalmente SQLITE_DB_PATH) antes de iniciar o desto "
                "para guardar o histórico de sessões permanentemente."
            ).classes("text-sm text-slate-400")

    def update_log_messages(self, message, number_of_lines=20):
        self.log_section.update_log_messages(message, number_of_lines)

    def refresh_log_display(self):
        self.log_section.refresh_log_display()

    def update_ui_system_info(self):
        """Update system stats in the UI."""
        panel = self.stats_panel
        show_cores = bool(getattr(panel.show_cpu_cores, "value", False)) and bool(panel.cpu_core_labels)
        stats = self.system_monitor.read(per_core=show_cores)

        def set_text(element, text):
            if element is not None:
                element.text = text

        def set_bar(element, percent):
            if element is not None:
                element.value = percent / 100

        set_text(panel.cpu_percent, f"{stats.cpu_percent:.1f}%")
        set_bar(panel.cpu_bar, stats.cpu_percent)
        for label, bar, core_percent in zip(panel.cpu_core_labels, panel.cpu_core_bars, stats.cpu_cores):
            set_text(label, f"{core_percent:.1f}%")
            set_bar(bar, core_percent)
        set_text(panel.memory_percent, f"{stats.memory_percent}%")
        set_bar(panel.memory_bar, stats.memory_percent)
        set_text(panel.memory_available, f"{stats.memory_available_gb} GB Available")
        set_text(panel.memory_used, f"{stats.memory_used_gb} GB Used")
        set_text(panel.disk_percent, f"{stats.disk_percent}%")
        set_bar(panel.disk_bar, stats.disk_percent)
        set_text(panel.disk_free, f"{stats.disk_free_gb} GB Free")
        set_text(panel.disk_used, f"{stats.disk_used_gb} GB Used")
        set_text(panel.tmux_cpu, f"tmux CPU: {stats.tmux_cpu}")
        set_text(panel.tmux_mem, f"tmux MEM: {stats.tmux_mem}")
        self.dashboard_page.tick(stats)

    def update_script_preview(self, e):
        """Update the script preview editor when a new script is selected."""
        selected = e.args
        script_files = self.get_script_files()
        # If selected is a list/tuple, get the first element
        if isinstance(selected, (list, tuple)):
            selected = selected[0]
        # If selected is a dict (option object), get the value
        if isinstance(selected, dict):
            selected = selected.get("value", "")
        # If selected is an int, treat it as an index
        if isinstance(selected, int):
            if 0 <= selected < len(script_files):
                selected = script_files[selected]
            else:
                selected = ""
        # Now selected should be a string (filename or display text)
        actual_filename = self.extract_script_filename(selected)
        script_path = self.tmux_manager.SCRIPTS_DIR / actual_filename
        if self.script_preview_editor is not None:
            if script_path.is_file():
                with open(script_path, "r") as f:
                    content = f.read()
                    self.ignore_next_edit = True  # Ignore the next edit event
                    self.script_preview_editor.value = content

                    # Update syntax highlighting based on script type
                    script_type = self.get_script_type(actual_filename)
                    if hasattr(self.script_preview_editor, "language"):
                        if script_type == "python":
                            self.script_preview_editor.language = "python"
                        elif script_type == "bash":
                            self.script_preview_editor.language = "bash"
            else:
                self.ignore_next_edit = True
                self.script_preview_editor.value = "# Script not found."

    def confirm_delete_script(self):
        """Show a confirmation dialog and delete the selected script if confirmed."""
        selected_script = (
            self.script_path_select.value
            if self.script_path_select is not None and hasattr(self.script_path_select, "value")
            else None
        )
        if not selected_script or selected_script == "No scripts found":
            msg = "No script selected to delete."
            logger.warning(msg)
            ui.notification(msg, type="warning")
            return

        actual_filename = self.extract_script_filename(selected_script)

        def do_delete():
            script_path = self.tmux_manager.SCRIPTS_DIR / actual_filename
            try:
                logger.info(f"Attempting to delete script: {script_path}")
                script_path.unlink()
                msg = f"Deleted script: {actual_filename}"
                logger.info(msg)
                ui.notification(msg, type="positive")
                self.refresh_script_list()
                if self.script_path_select is not None and hasattr(self.script_path_select, "value"):
                    self.update_script_preview(type("E", (), {"args": self.script_path_select.value})())
            except Exception as e:
                msg = f"Failed to delete: {e}"
                logger.error(msg)
                ui.notification(msg, type="negative")
            confirm_dialog.close()

        with ui.dialog() as confirm_dialog, ui.card():
            ui.label(f"Are you sure you want to delete '{actual_filename}'?")
            with ui.row():
                ui.button("Cancel", on_click=confirm_dialog.close)
                ui.button("Delete", color="red", on_click=do_delete)
        msg = f"Opened delete confirmation dialog for: {actual_filename}"
        logger.debug(msg)
        confirm_dialog.open()

    def save_current_script(self, script_edited):
        """Save the current script in the editor to its file."""
        selected_script = (
            self.script_path_select.value
            if self.script_path_select is not None and hasattr(self.script_path_select, "value")
            else None
        )
        if not selected_script or selected_script == "No scripts found":
            ui.notification("No script selected to save.", type="warning")
            return
        actual_filename = self.extract_script_filename(selected_script)
        script_path = self.tmux_manager.SCRIPTS_DIR / actual_filename
        try:
            with script_path.open("w") as f:
                if self.script_preview_editor is not None and hasattr(self.script_preview_editor, "value"):
                    f.write(self.script_preview_editor.value)
            os.chmod(script_path, 0o755)
            script_edited["changed"] = False
            ui.notification(f"Saved changes to {actual_filename}", type="positive")
        except Exception as e:
            logger.exception("Failed to save current script")
            ui.notification(f"Failed to save: {e}", type="negative")

    def save_as_new_dialog(self):
        """Open a dialog to save the current script as a new file."""
        with ui.dialog() as name_dialog, ui.card():
            name_input = ui.input(label="New Script Name (max 15 chars)").style("width: 100%;")
            error_label = ui.label("").style("color: red;")

            def do_save_as_new():
                name = name_input.value.strip().replace(" ", "_")[:15]
                if not self.is_valid_script_name(name):
                    error_label.text = "Name must be 1-15 characters, letters, numbers, _ or -."
                    return
                new_script_path = self.tmux_manager.SCRIPTS_DIR / f"{name}.sh"
                if new_script_path.exists():
                    error_label.text = "A script with this name already exists."
                    return
                try:
                    with new_script_path.open("w") as f:
                        if self.script_preview_editor is not None and hasattr(self.script_preview_editor, "value"):
                            f.write(self.script_preview_editor.value)
                    os.chmod(new_script_path, 0o755)
                    self.refresh_script_list()
                    if self.script_path_select is not None:
                        self.script_path_select.value = f"{name}.sh"
                    ui.notification(f"Script saved as {name}.sh", type="positive")
                    name_dialog.close()
                except Exception as e:
                    logger.exception("Failed to save as new script")
                    error_label.text = f"Failed to save: {e}"

            ui.button("Cancel", on_click=name_dialog.close)
            ui.button("Save", on_click=do_save_as_new)
        name_dialog.open()

    def chain_current_script(self):
        script_name = (
            self.script_path_select.value
            if self.script_path_select is not None and hasattr(self.script_path_select, "value")
            else None
        )
        arguments = (
            self.arguments_input.value
            if self.arguments_input is not None and hasattr(self.arguments_input, "value")
            else ""
        )
        if not script_name or script_name == "No scripts found":
            ui.notification("No script selected to chain.", type="warning")
            return
        actual_filename = self.extract_script_filename(script_name)
        script_path = self.tmux_manager.SCRIPTS_DIR / actual_filename
        self.chain_queue.append((str(script_path), arguments))
        ui.notification(f"Added {actual_filename} to chain.", type="positive")
        self.refresh_chain_queue_display()

    def refresh_chain_queue_display(self):
        """Update the chain queue display in the UI."""
        if not hasattr(self, "chain_queue_display") or not self.chain_queue_display:
            logger.warning("chain_queue_display is not set.")
            return
        self.chain_queue_display.clear()
        with self.chain_queue_display:
            if not self.chain_queue:
                ui.label("Chain queue is empty.").classes("text-slate-400 italic text-sm")
            else:
                for idx, (script, args) in enumerate(self.chain_queue, 1):
                    with ui.row().classes("w-full items-center gap-2 p-2 rounded-lg bg-slate-50 dark:bg-slate-800"):
                        ui.label(str(idx)).classes(
                            "bg-primary text-white rounded-full w-5 h-5 text-[10px] flex items-center justify-center font-bold"
                        )
                        ui.label(Path(script).name).classes("font-semibold text-sm")
                        ui.label(args).classes("text-xs text-slate-500 truncate flex-grow")

    def clear_chain_queue(self):
        """Clear all items from the chain queue."""
        if not self.chain_queue:
            ui.notification("Chain queue is already empty.", type="info")
            return

        queue_count = len(self.chain_queue)
        self.chain_queue.clear()
        self.refresh_chain_queue_display()
        ui.notification(f"Cleared {queue_count} item(s) from chain queue.", type="positive")
        logger.info(f"Chain queue cleared - removed {queue_count} items")
