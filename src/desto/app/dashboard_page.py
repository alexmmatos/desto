"""Dashboard page: KPI cards, system gauges, live CPU/memory history and recent activity.

Every number shown here is read live from DestoService / SystemMonitor - nothing is mocked.
"""

from collections import deque

from nicegui import ui

HISTORY_POINTS = 120  # ~2 minutes of history at the 1s fast-update tick
ACTIVITY_LIMIT = 8

_KPI_CARDS = [
    ("total", "Total de Scripts", "apps", "primary"),
    ("running", "Em Execução", "play_circle", "warning"),
    ("finished", "Parados", "check_circle", "positive"),
    ("failed", "Com Erro", "error", "negative"),
]


class DashboardPage:
    """Builds and refreshes the Dashboard tab panel."""

    def __init__(self, ui_manager):
        self.ui_manager = ui_manager
        self.cpu_history = deque(maxlen=HISTORY_POINTS)
        self.mem_history = deque(maxlen=HISTORY_POINTS)
        self.kpi_labels = {}
        self.chart = None
        self.activity_list = None
        self._activity = deque(maxlen=ACTIVITY_LIMIT)

    def build(self):
        with ui.column().classes("w-full gap-6"):
            with ui.row().classes("w-full gap-4 flex-wrap"):
                for key, label, icon, color in _KPI_CARDS:
                    with ui.card().classes("p-5 flex-1").style("min-width: 190px;"):
                        with ui.row().classes("items-center justify-between w-full"):
                            with ui.column().classes("gap-1"):
                                ui.label(label).classes("text-xs uppercase tracking-wider text-slate-400")
                                self.kpi_labels[key] = ui.label("0").classes("text-3xl font-bold text-white")
                            ui.icon(icon, color=color).classes("text-3xl opacity-80")

            with ui.row().classes("w-full gap-6 items-start"):
                with ui.card().classes("p-5").style("flex: 2; min-width: 360px;"):
                    ui.label("CPU & Memória").classes("text-sm font-semibold text-white mb-2")
                    self.chart = ui.echart(self._chart_options()).classes("w-full").style("height: 260px;")

                with ui.card().classes("p-5").style("flex: 1; min-width: 260px;"):
                    ui.label("Sistema").classes("text-sm font-semibold text-white mb-4")
                    self.ui_manager.stats_panel.build()

            with ui.card().classes("p-5 w-full"):
                ui.label("Atividade Recente").classes("text-sm font-semibold text-white mb-2")
                self.activity_list = ui.column().classes("w-full gap-1")
                self._render_activity()

        self.refresh()

    @staticmethod
    def _chart_options():
        border = "#27272A"
        return {
            "backgroundColor": "transparent",
            "textStyle": {"color": "#A1A1AA"},
            "tooltip": {"trigger": "axis"},
            "legend": {"data": ["CPU %", "Memória %"], "textStyle": {"color": "#A1A1AA"}},
            "grid": {"left": 45, "right": 20, "top": 40, "bottom": 30},
            "xAxis": {"type": "category", "data": [], "axisLine": {"lineStyle": {"color": border}}},
            "yAxis": {
                "type": "value",
                "min": 0,
                "max": 100,
                "axisLine": {"lineStyle": {"color": border}},
                "splitLine": {"lineStyle": {"color": border}},
            },
            "series": [
                {
                    "name": "CPU %",
                    "type": "line",
                    "showSymbol": False,
                    "smooth": True,
                    "areaStyle": {"opacity": 0.15},
                    "itemStyle": {"color": "#3B82F6"},
                    "data": [],
                },
                {
                    "name": "Memória %",
                    "type": "line",
                    "showSymbol": False,
                    "smooth": True,
                    "areaStyle": {"opacity": 0.15},
                    "itemStyle": {"color": "#8B5CF6"},
                    "data": [],
                },
            ],
        }

    def tick(self, stats) -> None:
        """Called on every fast (1s) update with the latest SystemStats."""
        self.cpu_history.append(round(stats.cpu_percent, 1))
        self.mem_history.append(round(stats.memory_percent, 1))
        if self.chart is None:
            return
        options = self.chart.options
        options["xAxis"]["data"] = list(range(len(self.cpu_history)))
        options["series"][0]["data"] = list(self.cpu_history)
        options["series"][1]["data"] = list(self.mem_history)
        self.chart.update()

    def refresh(self) -> None:
        """Refresh the KPI cards from real session counts."""
        try:
            counts = self.ui_manager.tmux_manager.snapshot().counts
        except Exception:
            counts = {}
        for key, label in self.kpi_labels.items():
            label.text = str(counts.get(key, 0))

    def push_activity(self, message: str, level: str = "info") -> None:
        """Record one real event (session started/finished/failed, ...) in the activity feed."""
        self._activity.appendleft((message, level))
        self._render_activity()

    def _render_activity(self) -> None:
        if self.activity_list is None:
            return
        self.activity_list.clear()
        with self.activity_list:
            if not self._activity:
                ui.label("Nenhuma atividade ainda.").classes("text-xs text-slate-500 italic")
                return
            colors = {"positive": "text-emerald-400", "negative": "text-red-400", "warning": "text-amber-400"}
            for message, level in self._activity:
                with ui.row().classes("items-center gap-2 text-xs"):
                    ui.icon("fiber_manual_record", size="8px").classes(colors.get(level, "text-slate-500"))
                    ui.label(message).classes("text-slate-300")
