"""Dark Material Design theme: standard Material palette, left to Quasar's own dark-mode styling.

Quasar (NiceGUI's underlying component library) already implements Material Design - cards get
their elevation/shadow, tabs get their ripple and active indicator, inputs get their underline, all
for free. This module only sets the Material color tokens and dark surface colors; it does not
override component backgrounds or borders with custom CSS.
"""

PALETTE = {
    "background": "#121212",  # Material dark theme baseline surface (elevation 0)
    "surface": "#1E1E1E",  # Material dark theme elevated surface (cards, drawer)
    "primary": "#2196F3",  # Material Blue 500
    "success": "#4CAF50",  # Material Green 500
    "danger": "#F44336",  # Material Red 500
    "warning": "#FFC107",  # Material Amber 500
    "text_secondary": "#9E9E9E",  # Material Grey 500
}


def apply(ui) -> None:
    """Set the Material color tokens and dark mode; component styling stays native Quasar."""
    ui.colors(
        primary=PALETTE["primary"],
        secondary=PALETTE["text_secondary"],
        accent=PALETTE["primary"],
        positive=PALETTE["success"],
        negative=PALETTE["danger"],
        warning=PALETTE["warning"],
        dark=PALETTE["surface"],
        dark_page=PALETTE["background"],
    )
    ui.query("body").classes(add="dark")
    ui.add_head_html(
        """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Roboto:wght@400;500;700&display=swap');
            body, .nicegui-content {
                font-family: 'Roboto', -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
                -webkit-font-smoothing: antialiased;
                -moz-osx-font-smoothing: grayscale;
            }
            .nicegui-content { padding: 0 !important; }
            .q-tab-panel { padding: 0 !important; }
            ::-webkit-scrollbar { width: 8px; height: 8px; }
            ::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.2); border-radius: 4px; }
            ::-webkit-scrollbar-track { background: transparent; }
        </style>
        """
    )
