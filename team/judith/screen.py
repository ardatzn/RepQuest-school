"""Judith Ilunga's screen: Workout Logging, History, and Streaks."""

from datetime import date

from kivy.metrics import dp
from kivy.uix.button import Button
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput

from repquest.ui.student import StudentScreen
from repquest.ui.widgets import Panel, body as body_text, caption
from team.judith import workout_logger as logger
from team.judith.assignment import ASSIGNMENT


class WorkoutLogScreen(StudentScreen):
    assignment = ASSIGNMENT

    def build_body(self, body):
        """Log sets for Workout A, then show history and streak."""
        self.pending = []

        card = Panel()
        card.add_widget(caption("LOG WORKOUT A"))
        self.profile = self._spinner("demo_deniz", ("demo_deniz", "demo_ece"))
        self.profile.bind(text=lambda *_: self._change_profile())
        self.exercise = self._spinner("bench_press", ("bench_press", "dumbbell_row", "squat"))
        self.weight = self._input("Weight (kg)", "float")
        self.reps = self._input("Reps", "int")
        for widget in (self.profile, self.exercise, self.weight, self.reps,
                       self._button("Add set", self._add_set),
                       self._button("Finish workout", self._finish)):
            card.add_widget(widget)
        self.message = body_text("No sets yet")
        card.add_widget(self.message)
        body.add_widget(card)

        results = Panel()
        results.add_widget(caption("HISTORY AND STREAK"))
        self.history = body_text("")
        results.add_widget(self.history)
        body.add_widget(results)
        self._refresh()

    def _spinner(self, text, values):
        return Spinner(text=text, values=values, size_hint_y=None, height=dp(48))

    def _input(self, hint, kind):
        return TextInput(hint_text=hint, input_filter=kind, multiline=False,
                         size_hint_y=None, height=dp(48))

    def _button(self, text, action):
        button = Button(text=text, size_hint_y=None, height=dp(48))
        button.bind(on_release=lambda *_: action())
        return button

    def _add_set(self):
        try:
            weight = float(self.weight.text)
            reps = int(self.reps.text)
        except ValueError:
            self.message.text = "Enter a weight and a number of reps"
            return
        if weight < 0 or reps < 1:
            self.message.text = "Reps must be at least 1"
            return
        self.pending.append(
            {"exercise_id": self.exercise.text, "weight_kg": weight, "reps": reps})
        self.message.text = f"{len(self.pending)} set(s) added"

    def _finish(self):
        if not self.pending:
            self.message.text = "Add at least one set first"
            return
        logger.finish_workout(self.profile.text, "workout_a", self.pending,
                              date.today().isoformat())
        self.pending = []
        self.message.text = "Workout saved"
        self._refresh()

    def _change_profile(self):
        self.pending = []
        self.message.text = "No sets yet"
        self._refresh()

    def _refresh(self):
        user_id = self.profile.text
        streak = logger.current_streak(user_id, date.today().isoformat())
        lines = [f"Streak: {streak} day(s)"]
        for workout in logger.workout_history(user_id):
            lines.append(f"{workout['training_date']}: {len(workout['sets'])} set(s)")
            for s in workout["sets"]:
                lines.append(f"  {s['exercise_id']}  {s['weight_kg']} kg x {s['reps']}")
        self.history.text = "\n".join(lines)
