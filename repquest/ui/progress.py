"""The Progress tab: totals, the training of the last weeks, strength, muscle balance and body weight."""

from __future__ import annotations

from datetime import date, timedelta

from kivy.app import App
from kivy.logger import Logger

from repquest import routes, stats, store, theme
from repquest.contracts import MUSCLE_GROUPS
from repquest.navigation import PROGRESS
from repquest.ui.charts import BarChart, LineChart, value_bars
from repquest.ui.exercise import strength_chart, strength_points
from repquest.ui.forms import ChipGroup, ChipScroll, FormField, message_label
from repquest.ui.student import AppScreen, load_error
from repquest.ui.widgets import (
    Dialog, ListRow, Panel, StatTile, TextButton, column, count_text, empty_state, label, rebuild, row, tab_page,
    tile_grid, title,
)

SHOWN_WEEKS = 8
BALANCE_DAYS = 30
SHOWN_EXERCISES = 8
MEASURES = {"volume": "Volume", "sets": "Sets", "workouts": "Workouts"}


class WeightDialog(Dialog):
    """Asks for today's body weight."""

    def __init__(self, last: float | None, on_saved):
        self.field = FormField("kg", numbers="float", text=stats.kg_text(last) if last else "")
        self.message = message_label()
        self._on_saved = on_saved
        super().__init__("Body weight today", self.field, self.message,
                         buttons=[("Save", self.save, "primary"), ("Cancel", None, "plain")])

    def save(self) -> bool:
        app = App.get_running_app()
        try:
            weight = float(self.field.text or 0)
            with app.open_data():
                store.save_body_weight(app.active_user_id, app.today(), weight)
        except ValueError as error:
            self.message.text = str(error)
            return False
        except Exception:
            Logger.exception("Progress: the body weight could not be saved")
            self.message.text = "This could not be saved. Please try again."
            return False
        self._on_saved()
        return True


class ProgressScreen(AppScreen):
    def __init__(self, **kwargs):
        super().__init__(name=PROGRESS.root, **kwargs)
        root, self.content = tab_page("Progress")
        self.add_widget(root)
        self.box = column(spacing=12)
        self.content.add_widget(self.box)
        self.measure, self.exercise_id = "volume", ""

    def refresh(self) -> None:
        app = App.get_running_app()
        summary = self.summary()
        try:
            with app.open_data():
                self.weights = store.body_weights(app.active_user_id)
        except Exception:
            summary = None
        if summary is None:
            rebuild(self.box, [load_error()])
            return
        self.data = summary
        history = summary.history
        links = [ListRow("History", lambda: app.open_screen(routes.HISTORY), "Calendar and all workouts", icon="calendar"),
                 ListRow("Leaderboard", lambda: app.open_screen(routes.LEADERBOARD), "This week's XP with friends",
                         icon="leaderboard")]
        self.history_row, self.leaderboard_row = links
        if not history:
            rebuild(self.box, [empty_state("chart", "No workouts yet", "Your charts start with your first workout."),
                               self._weight_card(), *links])
            return
        volume = sum(stats.volume(workout["sets"]) for workout in history)
        rebuild(self.box, [
            tile_grid([
                StatTile(str(len(history)), "WORKOUTS", "dumbbell"),
                StatTile(stats.volume_text(volume), "LIFTED", "weight"),
                StatTile(count_text(stats.best_streak(history), "day"), "BEST STREAK", "fire", theme.WARNING),
                StatTile(str(stats.record_count(history)), "RECORDS BROKEN", "trophy", theme.WARNING),
            ]),
            *links,
            self._weeks_card(history), self._strength_card(history), self._balance_card(history), self._weight_card(),
        ])

    # Weekly training ------------------------------------------------------------------------------------------------

    def _weeks_card(self, history: list) -> Panel:
        self.weeks = stats.weeks(history, App.get_running_app().today(), SHOWN_WEEKS)
        self.week_chart = BarChart()
        self.measure_chips = ChipGroup(list(MEASURES.items()), self.measure, self._show_weeks)
        self._show_weeks(self.measure)
        return Panel(title(f"Last {SHOWN_WEEKS} weeks"), self.measure_chips, self.week_chart)

    def _show_weeks(self, measure: str) -> None:
        self.measure = measure

        def text(week: stats.Week) -> str:
            values = {"volume": stats.volume_text(week.volume), "sets": count_text(week.sets, "set"),
                      "workouts": count_text(week.workouts, "workout")}
            last = week.monday + timedelta(days=6)
            return f"{week.monday.day} {week.monday:%b} – {last.day} {last:%b}: {values[measure]}"

        self.week_chart.show([(f"{week.monday.day} {week.monday:%b}", getattr(week, measure), text(week))
                              for week in self.weeks])

    # Strength -------------------------------------------------------------------------------------------------------

    def _strength_card(self, history: list) -> Panel:
        exercises = stats.trained_exercises(history)[:SHOWN_EXERCISES]
        if self.exercise_id not in {exercise.exercise_id for exercise in exercises}:
            self.exercise_id = exercises[0].exercise_id
        self.strength_box = column(spacing=8)
        self.exercise_chips = ChipScroll([(exercise.exercise_id, exercise.name) for exercise in exercises],
                                         self.exercise_id, self._show_strength)
        self._show_strength(self.exercise_id)
        return Panel(title("Strength"), self.exercise_chips, self.strength_box)

    def _show_strength(self, exercise_id: str) -> None:
        self.exercise_id = exercise_id
        sessions = stats.exercise_sessions(self.data.history, exercise_id)
        points, weighted = strength_points(sessions)
        change = points[-1][1] - points[0][1]
        unit = "kg" if weighted else "reps"
        text = f"Best set per training day, in {unit}"
        if change > 0:
            text += f" · +{stats.kg_text(change)} since {stats.day_name(points[0][0], App.get_running_app().today())}"
        self.strength_chart = strength_chart(sessions)
        rebuild(self.strength_box, [label(text, theme.TEXT_SECONDARY), self.strength_chart])

    # Muscle balance and body weight ---------------------------------------------------------------------------------

    @staticmethod
    def _balance_card(history: list) -> Panel:
        today = date.fromisoformat(App.get_running_app().today())
        sets = stats.muscle_sets(history, (today - timedelta(days=BALANCE_DAYS - 1)).isoformat())
        return Panel(title("Muscle balance"), label(f"Sets in the last {BALANCE_DAYS} days", theme.TEXT_SECONDARY),
                     value_bars([(MUSCLE_GROUPS[muscle], count, str(count)) for muscle, count in sets.items()]))

    def _weight_card(self) -> Panel:
        self.weight_button = TextButton("Log", self.log_weight, icon="add")
        card = Panel(row(title("Body weight"), self.weight_button))
        if self.weights:
            first, last = self.weights[0][1], self.weights[-1][1]
            text = f"{stats.kg_text(last)} kg"
            if len(self.weights) > 1:
                text += f" · {last - first:+.1f} kg since {stats.day_name(self.weights[0][0], App.get_running_app().today())}"
            card.add_widget(label(text, theme.TEXT_SECONDARY))
        if len(self.weights) > 1:
            card.add_widget(LineChart(self.weights, lambda index: f"{stats.kg_text(self.weights[index][1])} kg"))
        return card

    def log_weight(self) -> WeightDialog:
        dialog = WeightDialog(self.weights[-1][1] if self.weights else None, self.refresh)
        dialog.open()
        return dialog

