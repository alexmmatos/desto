"""Secrets Manager UI: encrypted global and per-script variables, injected into tmux session env."""

import json

from nicegui import ui

from desto.core.secrets import GLOBAL_SCOPE

_MASK = "••••••••"


class SecretsPage:
    """Lists global secrets and secrets scoped to each script; create/reveal/copy/delete."""

    def __init__(self, ui_manager):
        self.ui_manager = ui_manager
        self.container = None

    @property
    def store(self):
        return self.ui_manager.tmux_manager.secrets_store

    def build(self):
        with ui.row().classes("w-full justify-between items-center mb-4"):
            ui.label("Secrets Manager").classes("text-xl font-bold text-white")
            ui.button("Nova Secret", icon="add", on_click=self._open_create_dialog).props(
                "unelevated color=primary"
            )
        ui.label(
            "Os valores ficam criptografados em disco (~/.desto/secrets.json) e só são injetados "
            "no ambiente da sessão tmux no momento da execução - nunca aparecem no comando, no log "
            "ou no histórico do shell."
        ).classes("text-xs text-slate-500 mb-2")
        self.container = ui.column().classes("w-full gap-6")
        self.refresh()

    def refresh(self):
        if self.container is None:
            return
        self.container.clear()
        with self.container:
            ui.label("Global").classes("text-sm font-bold uppercase tracking-wider text-slate-500")
            self._render_group(self.store.list_secrets(GLOBAL_SCOPE))

            for script in self.ui_manager.get_script_files():
                secrets = self.store.list_secrets(script)
                if secrets:
                    ui.label(script).classes("text-sm font-bold uppercase tracking-wider text-slate-500 mt-2")
                    self._render_group(secrets)

    def _render_group(self, secrets):
        if not secrets:
            ui.label("Nenhuma secret cadastrada.").classes("text-sm text-slate-500 italic")
            return
        with ui.column().classes("w-full gap-2"):
            for secret in secrets:
                self._render_row(secret)

    def _render_row(self, secret):
        with ui.card().classes("p-3 w-full"):
            with ui.row().classes("w-full items-center justify-between gap-3"):
                with ui.column().classes("gap-0"):
                    ui.label(secret["name"]).classes("font-semibold text-white text-sm")
                    value_label = ui.label(_MASK).classes("font-mono text-xs text-slate-400")
                with ui.row().classes("gap-1"):
                    ui.button(
                        icon="visibility", on_click=lambda s=secret, lbl=value_label: self._toggle_reveal(s, lbl)
                    ).props("flat dense round color=secondary")
                    ui.button(icon="content_copy", on_click=lambda s=secret: self._copy_value(s)).props(
                        "flat dense round color=secondary"
                    )
                    ui.button(icon="delete", on_click=lambda s=secret: self._confirm_delete(s)).props(
                        "flat dense round color=negative"
                    )

    def _toggle_reveal(self, secret, label):
        if label.text == _MASK:
            label.text = self.store.reveal(secret["id"]) or "(erro ao decifrar)"
        else:
            label.text = _MASK

    def _copy_value(self, secret):
        value = self.store.reveal(secret["id"])
        if not value:
            ui.notification("Não foi possível ler esta secret.", type="negative")
            return
        ui.run_javascript(f"navigator.clipboard.writeText({json.dumps(value)})")
        ui.notification(f"'{secret['name']}' copiada para a área de transferência.", type="positive")

    def _confirm_delete(self, secret):
        with ui.dialog() as dialog, ui.card().classes("p-6"):
            ui.label(f"Excluir '{secret['name']}'?").classes("text-base font-bold text-white mb-2")
            ui.label("Esta ação não pode ser desfeita.").classes("text-sm text-slate-400 mb-4")

            def do_delete():
                self.store.delete_secret(secret["id"])
                dialog.close()
                self.refresh()

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancelar", on_click=dialog.close).props("flat color=slate-500")
                ui.button("Excluir", on_click=do_delete).props("unelevated color=negative")
        dialog.open()

    def _open_create_dialog(self):
        script_files = self.ui_manager.get_script_files()
        scope_options = {"Global": GLOBAL_SCOPE}
        scope_options.update({f: f for f in script_files})

        with ui.dialog() as dialog, ui.card().classes("p-6 w-96"):
            ui.label("Nova Secret").classes("text-lg font-bold text-white mb-4")
            name_input = ui.input(label="Nome (ex: API_KEY)").classes("w-full")
            value_input = ui.input(label="Valor", password=True, password_toggle_button=True).classes("w-full")
            scope_select = ui.select(list(scope_options.keys()), label="Escopo", value="Global").classes("w-full")
            error_label = ui.label("").classes("text-xs text-red-400 mt-1")

            def do_create():
                try:
                    self.store.add_secret(
                        name_input.value, value_input.value, scope_options[scope_select.value]
                    )
                except ValueError as e:
                    error_label.text = str(e)
                    return
                dialog.close()
                self.refresh()

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Cancelar", on_click=dialog.close).props("flat color=slate-500")
                ui.button("Criar", on_click=do_create).props("unelevated color=primary")
        dialog.open()
