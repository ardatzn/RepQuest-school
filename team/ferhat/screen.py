"""Ferhat Altunel's screen: Exercise Library, Search, and Filters.

Opened from Training → Exercise library, where a tap opens the exercise. A workout and a training day of the plan open
it with ``pick``: there a tap chooses exercises, and Add puts them into the workout or the day.
"""

from __future__ import annotations

from kivy.app import App
from kivy.metrics import dp

from repquest import routes, stats, theme
from repquest.contracts import MUSCLE_GROUPS
from repquest.ui.forms import ChipScroll, FormField
from repquest.ui.student import StudentScreen
from repquest.ui.widgets import Icon, ListRow, Panel, QuestButton, column, count_text, empty_state, label, rebuild
from team.ferhat import exercise_library
from team.ferhat.assignment import ASSIGNMENT

ALL = "all"


def muscle_text(exercise) -> str:
    """The main muscle, and then the muscles that help."""
    text = MUSCLE_GROUPS[exercise.primary_muscle]
    if exercise.secondary_muscles:
        text += " · Secondary: " + ", ".join(MUSCLE_GROUPS[m] for m in exercise.secondary_muscles)
    return text


class ExerciseLibraryScreen(StudentScreen):
    assignment = ASSIGNMENT
    page_title = "Exercises"

    def build_body(self, body_box) -> None:
        self.picking = False
        self.chosen: list[str] = []
        self.added: set[str] = set()
        self.search = FormField("Search exercises")
        self.search.bind(text=lambda *_: self.show_results())
        self.filter = ChipScroll([(ALL, "All"), *MUSCLE_GROUPS.items()], ALL, lambda _value: self.show_results())
        self.count = label("", theme.TEXT_SECONDARY)
        self.results = column(spacing=8)
        self.rows: dict[str, ListRow] = {}
        for widget in (self.search, self.filter, self.count, self.results):
            body_box.add_widget(widget)
        self._scroll = body_box.parent
        self.add_button = QuestButton("Add", primary=True, on_release=self.add_chosen)
        self.bottom = Panel(self.add_button, radius=0, padding=(dp(16), dp(10), dp(16), dp(12)))

    def _make_rows(self) -> None:
        """Make the rows when the screen opens for the first time, so they do not slow down the start of the app."""
        for exercise in exercise_library.all_exercises():
            mark, muscles = Icon("chevron_right", 22), muscle_text(exercise)
            item = ListRow(exercise.name, lambda exercise_id=exercise.exercise_id: self.tap(exercise_id),
                           muscles, trailing=mark)
            item.mark, item.muscles = mark, muscles
            self.rows[exercise.exercise_id] = item

    def show(self, argument: str) -> None:
        self.picking = argument == "pick"

    def refresh(self) -> None:
        if not self.rows:
            self._make_rows()
        self.chosen = []
        self.added = set(self._target().exercise_ids()) if self.picking else set()
        self.top_bar.title_label.text = "Add exercises" if self.picking else self.page_title
        self.search.text = ""
        self.filter.show(ALL)
        self._scroll.scroll_y = 1
        best = {} if self.picking else self._best_sets()
        for exercise_id, item in self.rows.items():
            record = best.get(exercise_id)
            item.detail.text = item.muscles + (f"\nBest: {stats.set_text(record)}" if record else "")
        self.show_results()
        self._show_marks()

    def _best_sets(self) -> dict:
        summary = self.summary()
        return stats.best_sets(summary.history) if summary else {}

    @staticmethod
    def _target():
        """The screen under this one, which gets the chosen exercises."""
        app = App.get_running_app()
        return app.manager.get_screen(routes.split(app.nav.current[-2])[0])

    def show_results(self) -> None:
        """Show the exercises that match the search and the filter."""
        muscle = None if self.filter.value == ALL else self.filter.value
        found = exercise_library.search_exercises(self.search.text, muscle)
        self.count.text = count_text(len(found), "exercise")
        rebuild(self.results, [self.rows[exercise.exercise_id] for exercise in found]
                or [empty_state("search", "Nothing found")])

    def tap(self, exercise_id: str) -> None:
        if not self.picking:
            App.get_running_app().open_screen(routes.EXERCISE, exercise_id)
        elif exercise_id not in self.added:
            if exercise_id in self.chosen:
                self.chosen.remove(exercise_id)
            else:
                self.chosen.append(exercise_id)
            self._show_marks()

    def _show_marks(self) -> None:
        for exercise_id, item in self.rows.items():
            on = exercise_id in self.chosen or exercise_id in self.added
            item.mark.show("check" if on else "add" if self.picking else "chevron_right")
            item.mark.color = theme.PRIMARY if on else theme.TEXT_SECONDARY
            item.opacity = 0.5 if exercise_id in self.added else 1
        if self.bottom.parent:
            self.root_box.remove_widget(self.bottom)
        if self.chosen:
            self.add_button.label.text = f"Add {count_text(len(self.chosen), 'exercise')}"
            self.root_box.add_widget(self.bottom)

    def add_chosen(self) -> None:
        self._target().add_exercises(self.chosen)
        App.get_running_app().go_back()
