"""Ferhat Altunel's screen: Exercise Library, Search, and Filters."""

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.textinput import TextInput

from repquest import theme
from repquest.contracts import MUSCLE_GROUPS
from repquest.ui.student import StudentScreen
from repquest.ui.widgets import Panel, QuestButton, caption, label, title
from team.ferhat.assignment import ASSIGNMENT
from team.ferhat.exercise_library import search_exercises


def _auto_height(box):
    box.size_hint_y = None
    box.bind(minimum_height=box.setter("height"))
    return box


class ExerciseLibraryScreen(StudentScreen):
    assignment = ASSIGNMENT

    def build_body(self, body) -> None:
        self.muscle_group = None
        self.search_input = TextInput(hint_text="Search by name", multiline=False,
                                      size_hint_y=None, height=dp(48))
        self.search_input.bind(text=lambda *_: self.refresh())
        self.filters = _auto_height(GridLayout(cols=2, spacing=dp(8)))
        self.results = _auto_height(BoxLayout(orientation="vertical", spacing=dp(8)))
        for widget in (self.search_input, self.filters, self.results):
            body.add_widget(widget)
        self.refresh()

    def set_filter(self, muscle_group) -> None:
        self.muscle_group = muscle_group
        self.refresh()

    def refresh(self) -> None:
        self.filters.clear_widgets()
        for key, text in [(None, "All"), *MUSCLE_GROUPS.items()]:
            self.filters.add_widget(QuestButton(
                text, primary=key == self.muscle_group,
                on_release=lambda key=key: self.set_filter(key)))

        self.results.clear_widgets()
        found = search_exercises(self.search_input.text, self.muscle_group)
        self.results.add_widget(caption(f"{len(found)} EXERCISES" if found else "NO EXERCISES FOUND"))
        for exercise in found:
            card = Panel()
            card.add_widget(title(exercise.name))
            text = MUSCLE_GROUPS[exercise.primary_muscle]
            if exercise.secondary_muscles:
                text += " · Secondary: " + ", ".join(MUSCLE_GROUPS[m] for m in exercise.secondary_muscles)
            card.add_widget(label(text, theme.PRIMARY_LIGHT))
            self.results.add_widget(card)
