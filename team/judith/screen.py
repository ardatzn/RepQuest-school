"""Judith Ilunga's screen: Workout Logging, History, and Streaks.

Opened from Training → History, Progress → Consistency and Home → Log a workout.
From top to bottom: the workout being logged, the streak, the history and the assignment.
"""

from __future__ import annotations

from itertools import groupby

from kivy.app import App
from kivy.logger import Logger
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from repquest import theme
from repquest.demo_data import WORKOUT_A
from repquest.ui.forms import DropList, FormField, ProfileSwitch, assignment_panel, column, message_label, rebuild
from repquest.ui.home import streak_text
from repquest.ui.student import StudentScreen
from repquest.ui.widgets import Panel, QuestButton, body as body_text, caption, label, title
from team.ferhat.exercise_library import LIBRARY, exercise_by_id
from team.judith import workout_logger as logger
from team.judith.assignment import ASSIGNMENT
from team.mehmet_arif import integration

NO_SETS = "No sets yet"
SAVE_ERROR = "Error: The workout could not be saved. Your sets are still here, please try again."
LOAD_ERROR = "Error: The history could not be read. Close the app and try again."
SHOWN_WORKOUTS = 10


def _set_lines(sets: list) -> list:
    """One line per exercise in a row, such as ``Squat: 40 kg × 8, 45 kg × 6``."""
    lines = []
    for exercise_id, items in groupby(sets, key=lambda s: s["exercise_id"]):
        exercise = exercise_by_id(exercise_id)
        values = ", ".join(f"{s['weight_kg']:g} kg × {s['reps']}" for s in items)
        lines.append(label(f"{exercise.name if exercise else exercise_id}: {values}"))
    return lines


def _count(number: int, word: str) -> str:
    return f"{number} {word}" + ("" if number == 1 else "s")


class WorkoutLogScreen(StudentScreen):
    assignment = ASSIGNMENT

    def build_body(self, body):
        """Log sets for any library exercise, then show the streak and the history."""
        self.pending = []
        self.exercise_ids = {exercise.name: exercise.exercise_id for exercise in LIBRARY}

        card = Panel()
        card.add_widget(caption("LOG A WORKOUT"))
        self.exercise = DropList(list(self.exercise_ids))
        self.weight = FormField("0 or more", input_filter="float", input_type="number")
        self.reps = FormField("Number", input_filter="int", input_type="number")
        numbers = BoxLayout(size_hint_y=None, spacing=dp(8))
        numbers.bind(minimum_height=numbers.setter("height"))
        for name, field in (("WEIGHT (KG)", self.weight), ("REPS", self.reps)):
            part = column(caption(name), field)
            part.pos_hint = {"top": 1}
            numbers.add_widget(part)
        self.add_button = QuestButton("Add set", on_release=self._add_set)
        self.finish_button = QuestButton("Finish workout", primary=True, on_release=self._finish)
        self.message = message_label()
        self.pending_box = column()
        for widget in (ProfileSwitch(), column(caption("EXERCISE · TAP TO CHOOSE"), self.exercise), numbers,
                       self.add_button, self.message, self.pending_box, self.finish_button):
            card.add_widget(widget)

        streak = Panel()
        self.streak = title("")
        self.total = label("")
        for widget in (caption("STREAK"), self.streak, self.total):
            streak.add_widget(widget)

        self.history = column(spacing=8)
        for widget in (card, streak, column(caption("HISTORY"), self.history), assignment_panel(self.assignment)):
            body.add_widget(widget)
        self._user_id = App.get_running_app().active_user_id
        self._show_message(NO_SETS)

    def _show_message(self, text, color=theme.TEXT_PRIMARY):
        self.message.color = color
        self.message.text = text
        rebuild(self.pending_box, _set_lines(self.pending))

    def _add_set(self):
        try:
            weight = float(self.weight.text)
            reps = int(self.reps.text)
        except ValueError:
            self._show_message("Enter a weight and a number of reps", theme.WARNING)
            return
        if weight < 0 or reps < 1:
            self._show_message("Weight cannot be negative and reps must be at least 1", theme.WARNING)
            return
        self.pending.append(
            {"exercise_id": self.exercise_ids[self.exercise.text], "weight_kg": weight, "reps": reps})
        self._show_message(f"{_count(len(self.pending), 'set')} added")

    def _finish(self):
        if not self.pending:
            self._show_message("Add at least one set first", theme.WARNING)
            return
        app = App.get_running_app()
        # A workout with other exercises than Workout A was chosen freely, so it has no template.
        workout_a = {item.exercise_id for item in WORKOUT_A.exercises}
        template_id = WORKOUT_A.template_id if {s["exercise_id"] for s in self.pending} == workout_a else None
        try:
            with app.open_data():
                _workout_id, xp = integration.complete_workout(app.active_user_id, template_id, self.pending, app.today())
        except Exception:  # The app must stay open; the log has the details.
            Logger.exception("WorkoutLog: the workout could not be saved")
            self._show_message(SAVE_ERROR, theme.WARNING)
            return
        self.pending = []
        self._show_message(f"Workout saved · +{xp} XP", theme.SUCCESS)
        self.refresh()

    def refresh(self):
        """Show the streak and the history of the active profile. Another profile starts with an empty workout."""
        app = App.get_running_app()
        if app.active_user_id != self._user_id:
            self._user_id = app.active_user_id
            self.pending = []
            self._show_message(NO_SETS)
        try:
            with app.open_data():
                history = logger.workout_history(app.active_user_id)
                streak = logger.current_streak(app.active_user_id, app.today())
        except Exception:
            Logger.exception("WorkoutLog: the history could not be read")
            rebuild(self.history, [label(LOAD_ERROR, theme.WARNING)])
            return
        self.streak.text = streak_text(streak)
        self.total.text = f"{_count(len(history), 'workout')} in total"
        cards = [self._workout_card(workout) for workout in history[:SHOWN_WORKOUTS]]
        if len(history) > SHOWN_WORKOUTS:
            cards.append(caption(f"The newest {SHOWN_WORKOUTS} of {len(history)} workouts."))
        rebuild(self.history, cards or [label("No workouts yet.", theme.TEXT_PRIMARY)])

    @staticmethod
    def _workout_card(workout):
        card = Panel()
        name = WORKOUT_A.name if workout["template_id"] == WORKOUT_A.template_id else "Own workout"
        card.add_widget(body_text(f"{workout['training_date']} · {name}", theme.TEXT_PRIMARY))
        card.add_widget(caption(_count(len(workout["sets"]), "set")))
        for line in _set_lines(workout["sets"]):
            card.add_widget(line)
        return card
