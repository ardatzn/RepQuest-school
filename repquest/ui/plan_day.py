"""Changes one training day of the plan: its exercises, their order of adding and the number of sets."""

from __future__ import annotations

from kivy.app import App
from kivy.logger import Logger

from repquest import routes, stats, theme
from repquest.ui.forms import Stepper, message_label
from repquest.ui.student import AppScreen
from repquest.ui.widgets import (
    IconButton, Panel, QuestButton, child_page, column, confirm, empty_state, rebuild, row, title,
)
from team.arda import plan_generator

SAVE_ERROR = "The day could not be saved. Please try again."
MAX_SETS = 10


class PlanDayScreen(AppScreen):
    """The argument is the number of the training day. A number after the last day makes a new day."""

    def __init__(self, **kwargs):
        super().__init__(name=routes.PLAN_DAY, **kwargs)
        root, content, self.top_bar = child_page("Training day", subtitle="")
        self.add_widget(root)
        self.day = 0
        self.items: list[dict] = []
        self._loaded: tuple | None = None
        self.cards_box = column(spacing=12)
        self.message = message_label(theme.WARNING)
        self.add_button = QuestButton("Add exercise", icon="add",
                                      on_release=lambda: App.get_running_app().open_screen(routes.LIBRARY, "pick"))
        self.save_button = QuestButton("Save day", primary=True, on_release=self.save)
        self.delete_button = QuestButton("Delete day", icon="delete", danger=True, on_release=self.delete)
        for widget in (self.cards_box, self.add_button, self.message, self.save_button, self.delete_button):
            content.add_widget(widget)

    def show(self, argument: str) -> None:
        self.day = int(argument)

    def refresh(self) -> None:
        app = App.get_running_app()
        if self._loaded != (app.active_user_id, self.day):  # Back from the library the changes are still here.
            summary = self.summary()
            days = summary.plan_days() if summary else {}
            self.is_new = self.day not in days
            self.items = [{"exercise_id": item["exercise_id"], "set_count": item["set_count"]}
                          for item in days.get(self.day, [])]
            self._loaded = (app.active_user_id, self.day)
            self.message.text = ""
        self._show()

    def leave(self) -> None:
        app = App.get_running_app()
        if routes.route(routes.PLAN_DAY, self.day) not in app.nav.stack_of("training"):
            self._loaded = None

    def _show(self) -> None:
        self.top_bar.title_label.text = f"Day {self.day}"
        self.top_bar.subtitle_label.text = stats.muscle_title(self.exercise_ids()) if self.items else "New day"
        self.steppers = [Stepper(item["set_count"], 1, MAX_SETS, unit="sets",
                                 on_change=lambda value, item=item: item.update(set_count=value)) for item in self.items]
        cards = [Panel(row(title(stats.exercise_name(item["exercise_id"])),
                           IconButton("close", lambda item=item: self.remove(item), theme.TEXT_SECONDARY, size=40,
                                      icon_size=20)), stepper) for item, stepper in zip(self.items, self.steppers)]
        rebuild(self.cards_box, cards or [empty_state("list", "No exercises yet")])
        self.delete_button.disabled = self.is_new
        self.delete_button.opacity = 0 if self.is_new else 1

    # Called by the exercise library.
    def exercise_ids(self) -> list[str]:
        return [item["exercise_id"] for item in self.items]

    def add_exercises(self, exercise_ids: list[str]) -> None:
        self.items += [{"exercise_id": exercise_id, "set_count": 3} for exercise_id in exercise_ids
                       if exercise_id not in self.exercise_ids()]

    def remove(self, item: dict) -> None:
        self.items = [other for other in self.items if other is not item]
        self._show()

    def save(self) -> None:
        if not self.items:
            self.message.text = "Add at least one exercise."
            return
        self._write(self.items)

    def delete(self):
        return confirm("Delete this training day?", "Your finished workouts stay.", "Delete day",
                       lambda: self._write([]))

    def _write(self, items: list[dict]) -> None:
        app = App.get_running_app()
        try:
            with app.open_data():
                plan_generator.save_day(app.active_user_id, self.day, items)
        except Exception:
            Logger.exception("Plan: the day could not be saved")
            self.message.text = SAVE_ERROR
            return
        app.go_back()
