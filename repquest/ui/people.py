"""The welcome screen of the first start and the settings: the people on this phone, the weekly goal and the rest time."""

from __future__ import annotations

from kivy.app import App
from kivy.logger import Logger
from kivy.metrics import dp
from kivy.utils import escape_markup

from repquest import __version__, routes, store, theme
from repquest.features import Summary
from repquest.ui.avatar import CharacterView
from repquest.ui.forms import ChoiceRow, FormField, Stepper, message_label
from repquest.ui.student import AppScreen, load_error
from repquest.ui.widgets import (
    Dialog, Icon, ListRow, Panel, QuestButton, Text, TextButton, caption, child_page, column, confirm, label, rebuild,
    scroll_column, section, spacer, title,
)

SAVE_ERROR = "This could not be saved. Please try again."
TAPS_FOR_DATABASE = 5
REST_CHOICES = ((60, "1:00"), (90, "1:30"), (120, "2:00"), (180, "3:00"))


class WelcomeScreen(AppScreen):
    """Asks for a name and a weekly goal. After that the app opens on Today."""

    def __init__(self, **kwargs):
        super().__init__(name=routes.WELCOME, **kwargs)
        scroll, content = scroll_column((dp(24), dp(28), dp(24), dp(24)), spacing=14)
        self.add_widget(scroll)
        self.character = CharacterView(size_hint_y=None, height=dp(230))
        self.character.show(Summary())
        self.name_field = FormField("Your name")
        self.name_field.bind(on_text_validate=lambda *_: self.start())
        self.goal = Stepper(store.DEFAULT_SETTINGS["weekly_goal"], 1, 7, unit="days a week")
        self.message = message_label()
        self.start_button = QuestButton("Get started", primary=True, on_release=self.start)
        for widget in (
            self.character,
            Text("REPQUEST", theme.HERO_NUMBER, theme.TEXT_PRIMARY, halign="center"),
            label("Log your training. Level up your character.", theme.TEXT_SECONDARY, halign="center"),
            spacer(4),
            column(caption("NAME"), self.name_field, spacing=6),
            column(caption("TRAINING GOAL"), self.goal, spacing=6),
            self.message, self.start_button,
        ):
            content.add_widget(widget)

    def start(self) -> None:
        app = App.get_running_app()
        try:
            with app.open_data():
                user_id = store.create_person(self.name_field.text)
                store.save_settings(user_id, weekly_goal=self.goal.value)
        except ValueError as error:
            self.message.text = str(error)
            return
        except Exception:
            Logger.exception("Welcome: the person could not be saved")
            self.message.text = SAVE_ERROR
            return
        self.message.text = self.name_field.text = ""
        app.load_person()
        app.go_home()


class NameDialog(Dialog):
    """Asks for one name. ``save`` may raise ``ValueError`` with a message for the person."""

    def __init__(self, dialog_title: str, button: str, save, name: str = ""):
        self.field = FormField("Name", text=name)
        self.message = message_label()
        self._save = save
        super().__init__(dialog_title, self.field, self.message,
                         buttons=[(button, self.save, "primary"), ("Cancel", None, "plain")])

    def save(self) -> bool:
        try:
            self._save(self.field.text)
        except ValueError as error:
            self.message.text = str(error)
            return False
        except Exception:
            Logger.exception("Settings: the name could not be saved")
            self.message.text = SAVE_ERROR
            return False
        return True


class SettingsScreen(AppScreen):
    def __init__(self, **kwargs):
        super().__init__(name=routes.SETTINGS, **kwargs)
        root, self.content, self.top_bar = child_page("Settings")
        self.add_widget(root)
        self._taps = 0

    def refresh(self) -> None:
        app = App.get_running_app()
        self._taps = 0
        try:
            with app.open_data():
                people, settings = store.people(), store.settings(app.active_user_id)
        except Exception:
            Logger.exception("Settings: the data could not be read")
            rebuild(self.content, [load_error()])
            return
        self.goal = Stepper(settings["weekly_goal"], 1, 7, unit="days a week",
                            on_change=lambda value: self._set(weekly_goal=value))
        self.rest = ChoiceRow(REST_CHOICES, settings["rest_seconds"], lambda value: self._set(rest_seconds=value))
        self.people_rows = {person["user_id"]: self._person_row(person) for person in people}
        self.version_row = ListRow("Version", self._version_tapped, chevron=False,
                                   trailing=label(__version__, theme.TEXT_SECONDARY, wrap=False))
        rebuild(self.content, [
            section("Profile"),
            ListRow(escape_markup(app.active_name), self.rename, "Change name", icon="edit"),
            section("Training"),
            Panel(title("Weekly goal"), self.goal),
            Panel(title("Rest between sets"), self.rest),
            section("People on this phone", TextButton("Add", self.add_person, icon="person_add")),
            *self.people_rows.values(),
            section("About"),
            self.version_row,
            spacer(4),
            QuestButton("Delete this profile", danger=True, on_release=self.delete, icon="delete"),
        ])

    def _person_row(self, person: dict) -> ListRow:
        active = person["user_id"] == App.get_running_app().active_user_id
        return ListRow(escape_markup(person["display_name"]),
                       None if active else lambda: App.get_running_app().use_person(person["user_id"]),
                       "Active" if active else "Tap to switch", icon="person",
                       trailing=Icon("check", 22, theme.PRIMARY) if active else Icon("swap", 22))

    def _set(self, **changes) -> None:
        app = App.get_running_app()
        with app.open_data():
            store.save_settings(app.active_user_id, **changes)

    def rename(self) -> NameDialog:
        app = App.get_running_app()

        def save(name: str) -> None:
            with app.open_data():
                store.rename_person(app.active_user_id, name)
            app.load_person()
            self.refresh()

        dialog = NameDialog("Change name", "Save", save, app.active_name)
        dialog.open()
        return dialog

    def add_person(self) -> NameDialog:
        app = App.get_running_app()

        def save(name: str) -> None:
            app.save_open_work()
            with app.open_data():
                user_id = store.create_person(name)
            app.use_person(user_id)

        dialog = NameDialog("Add a person", "Add and switch", save)
        dialog.open()
        return dialog

    def delete(self) -> Dialog:
        app = App.get_running_app()

        def action() -> None:
            with app.open_data():
                store.delete_person(app.active_user_id)
            app.manager.get_screen(routes.LOG).forget_draft()
            app.load_person()
            if app.active_user_id:
                app.use_person(app.active_user_id)
            else:
                app.go_home()

        return confirm(f"Delete {escape_markup(app.active_name)}?",
                       "All workouts, the plan and the character of this profile are deleted. This cannot be undone.",
                       "Delete profile", action)

    def _version_tapped(self) -> None:
        """Like the developer options of Android: five taps open the database screen."""
        self._taps += 1
        if self._taps >= TAPS_FOR_DATABASE:
            self._taps = 0
            App.get_running_app().open_screen(routes.DATABASE)

