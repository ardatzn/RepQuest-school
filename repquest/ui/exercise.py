"""One exercise: its muscles, the records and the way the best set has changed."""

from __future__ import annotations

from kivy.app import App

from repquest import routes, stats, theme
from repquest.ui.cards import muscle_badges
from repquest.ui.charts import LineChart
from repquest.ui.student import AppScreen, load_error
from repquest.ui.widgets import (
    Panel, QuestButton, StatTile, child_page, column, count_text, empty_state, label, rebuild, row, section, tile_grid,
    title,
)

SHOWN_SESSIONS = 8


def strength_points(sessions: list) -> tuple[list, bool]:
    """The best set of every training day as (day, value), and whether the value is a weight.

    An exercise that was always done with body weight only is shown by its reps.
    """
    weighted = any(session.best["weight_kg"] for session in sessions)
    key = "weight_kg" if weighted else "reps"
    return [(session.day, session.best[key]) for session in sessions], weighted


def strength_chart(sessions: list) -> LineChart:
    points, _ = strength_points(sessions)
    return LineChart(points, lambda index: stats.set_text(sessions[index].best))


class ExerciseScreen(AppScreen):
    def __init__(self, **kwargs):
        super().__init__(name=routes.EXERCISE, **kwargs)
        root, self.content, self.top_bar = child_page("Exercise")
        self.add_widget(root)
        self.exercise_id = ""

    def show(self, argument: str) -> None:
        self.exercise_id = argument

    def refresh(self) -> None:
        app = App.get_running_app()
        self.top_bar.title_label.text = stats.exercise_name(self.exercise_id)
        self.content.parent.scroll_y = 1
        summary = self.summary()
        if summary is None:
            rebuild(self.content, [load_error()])
            return
        sessions = stats.exercise_sessions(summary.history, self.exercise_id)
        badges = row(*muscle_badges(self.exercise_id), spacing=6, size_hint_x=None)
        badges.bind(minimum_width=badges.setter("width"))
        widgets = [badges]
        if sessions:
            widgets += self._records(sessions)
        else:
            widgets.append(empty_state("chart", "Not trained yet"))
        if app.nav.stack_of(app.nav.current_tab)[-2:-1] != (routes.LOG,):
            log = app.manager.get_screen(routes.LOG)
            self.start_button = QuestButton("Train this exercise", primary=True, icon="play", on_release=lambda: log.begin(
                app.today(), exercise_id=self.exercise_id))
            widgets.append(self.start_button)
        rebuild(self.content, widgets)

    @staticmethod
    def _records(sessions: list) -> list:
        app = App.get_running_app()
        best = max((session.best for session in sessions), key=stats.strength_key)
        weighted = strength_points(sessions)[1]
        one_rep = max(stats.estimated_max(item) for session in sessions for item in session.sets)
        tiles = [StatTile(stats.set_text(best), "BEST SET", "trophy", theme.WARNING),
                 StatTile(str(len(sessions)), "TRAINING DAYS")]
        if weighted:
            tiles += [StatTile(f"{one_rep:.0f} kg", "ESTIMATED 1 REP MAX"),
                      StatTile(stats.volume_text(sum(stats.volume(session.sets) for session in sessions)), "LIFTED")]
        recent = [row(label(stats.day_name(session.day, app.today()), theme.TEXT_SECONDARY, size_hint_x=0.6),
                      label(", ".join(map(stats.set_text, session.sets)), theme.TEXT_PRIMARY, halign="right"), align="top")
                  for session in reversed(sessions[-SHOWN_SESSIONS:])]
        return [tile_grid(tiles),
                Panel(title("Best set" + (" (kg)" if weighted else " (reps)")), strength_chart(sessions)),
                section("Last sessions", label(count_text(len(sessions), "session"), theme.TEXT_SECONDARY, wrap=False)),
                Panel(column(*recent, spacing=8))]
