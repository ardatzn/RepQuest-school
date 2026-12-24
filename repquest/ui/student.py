"""Base class for the six team screens in ``team/<name>/screen.py``.

A subclass sets ``assignment`` and builds its page in ``build_body``. ``refresh`` runs every time the screen opens and
when another person is chosen. ``show`` receives the text after the colon when a screen is opened with one, for example
``team_ferhat:pick``.
"""

from __future__ import annotations

from kivy.app import App
from kivy.logger import Logger
from kivy.uix.screenmanager import Screen
from kivy.uix.widget import Widget

from repquest.assignments import Assignment
from repquest.features import Summary
from repquest.ui.widgets import child_page, empty_state

LOAD_ERROR = "Your data could not be read"


class AppScreen(Screen):
    """A screen that shows the summary of the active person."""

    def show(self, argument: str) -> None:
        """Called before the screen opens, with the text after the colon of its route."""

    def leave(self) -> None:
        """Called before another screen reads its data, when this one closes."""

    def refresh(self) -> None:
        """Show the saved data of the active person."""

    def summary(self) -> Summary | None:
        """The saved progress, or None when it cannot be read. The log has the details."""
        try:
            return App.get_running_app().summary()
        except Exception:
            Logger.exception("RepQuestSchool: %s could not read the data", self.name)
            return None

    def on_pre_enter(self, *args) -> None:
        self.refresh()


def load_error() -> Widget:
    return empty_state("close", LOAD_ERROR, "Close the app and open it again.")


class StudentScreen(AppScreen):
    """A screen owned by one student."""

    assignment: Assignment
    page_title = ""  # The name of the feature is used when a screen has no shorter title.

    def __init__(self, **kwargs):
        kwargs.setdefault("name", self.assignment.screen_name)
        super().__init__(**kwargs)
        root, content, self.top_bar = child_page(self.page_title or self.assignment.feature,
                                                 actions=self.top_actions())
        self.add_widget(root)
        self.root_box = root
        self.build_body(content)

    def top_actions(self) -> list:
        """Buttons at the right of the title."""
        return []

    def build_body(self, body_box) -> None:
        raise NotImplementedError
