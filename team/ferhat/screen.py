"""Ferhat Altunel's screen: Exercise Library, Search, and Filters.

Opened from Training → Exercise Library.
From top to bottom: the search field, the muscle group filter, the matching exercises and the assignment.
"""

from __future__ import annotations

from repquest import theme
from repquest.contracts import MUSCLE_GROUPS, Exercise
from repquest.ui.forms import ChoiceRow, FormField, assignment_panel, column, rebuild
from repquest.ui.student import StudentScreen
from repquest.ui.widgets import Panel, caption, label, title
from team.ferhat.assignment import ASSIGNMENT
from team.ferhat.exercise_library import LIBRARY, search_exercises

NO_MATCH = "No exercise matches. Try another word or the All filter."


class ExerciseLibraryScreen(StudentScreen):
    assignment = ASSIGNMENT

    def build_body(self, body_box) -> None:
        self.search = FormField("Search by name")
        self.search.bind(text=lambda *_: self.show_results())
        self.filters = ChoiceRow([(None, "All"), *MUSCLE_GROUPS.items()], cols=2,
                                 on_change=lambda _muscle: self.show_results())
        self.count = caption("", theme.PRIMARY_LIGHT)
        self.results = column(spacing=8)
        for widget in (self.search, column(caption("MUSCLE GROUP"), self.filters), self.count, self.results,
                       assignment_panel(self.assignment)):
            body_box.add_widget(widget)

    def refresh(self) -> None:
        self.show_results()

    def show_results(self) -> None:
        """Show the exercises that match the search text and the chosen muscle group."""
        found = search_exercises(self.search.text, self.filters.value)
        self.count.text = f"{len(found)} OF {len(LIBRARY)} EXERCISES"
        rebuild(self.results, [self._card(exercise) for exercise in found] or [label(NO_MATCH, theme.TEXT_PRIMARY)])

    @staticmethod
    def _card(exercise: Exercise) -> Panel:
        card = Panel()
        card.add_widget(title(exercise.name))
        muscles = MUSCLE_GROUPS[exercise.primary_muscle]
        if exercise.secondary_muscles:
            muscles += " · Also: " + ", ".join(MUSCLE_GROUPS[muscle] for muscle in exercise.secondary_muscles)
        card.add_widget(label(muscles))
        card.add_widget(caption(f"exercise_id: {exercise.exercise_id}"))
        return card
