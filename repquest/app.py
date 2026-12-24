"""The RepQuest School Kivy app: the four bottom tabs, their back stacks, the active person and the local database."""

from __future__ import annotations

import os
from contextlib import closing
from datetime import date

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.logger import Logger
from kivy.properties import StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.modalview import ModalView
from kivy.uix.screenmanager import NoTransition, ScreenManager, SlideTransition

from repquest import db, features, routes, store, theme
from repquest.navigation import TABS, TabStacks
from repquest.team_registry import screen_classes
from repquest.ui.exercise import ExerciseScreen
from repquest.ui.history import HistoryScreen, WorkoutScreen
from repquest.ui.home import HomeScreen
from repquest.ui.people import SettingsScreen, WelcomeScreen
from repquest.ui.plan_day import PlanDayScreen
from repquest.ui.progress import ProgressScreen
from repquest.ui.tabs import HeroScreen, TrainingScreen
from repquest.ui.widgets import BottomBar, ensure_fonts

ANDROID_BACK_KEY = 27


class RepQuestSchoolApp(App):
    title = "RepQuest School"
    icon = "assets/icon.png"
    active_user_id = StringProperty("")  # Empty until somebody has entered a name on the welcome screen.
    active_name = StringProperty("")

    def build(self):
        Window.clearcolor = theme.BACKGROUND
        Window.softinput_mode = "below_target"  # The phone keyboard never covers the field being typed in.
        ensure_fonts()
        self.database_ok = self.setup_database()
        self.nav = TabStacks()
        self.manager = ScreenManager(transition=NoTransition())
        # The first screen opens at once, so it is the one that needs no data and no other screen.
        for screen_class in (WelcomeScreen, HomeScreen, TrainingScreen, ProgressScreen, HeroScreen, SettingsScreen,
                             HistoryScreen, WorkoutScreen, ExerciseScreen, PlanDayScreen, *screen_classes()):
            self.manager.add_widget(screen_class())
        self.bottom_bar = BottomBar(on_select=self.select_tab)
        root = BoxLayout(orientation="vertical")
        root.add_widget(self.manager)
        Window.bind(on_keyboard=self._on_keyboard)
        self.root_box = root
        self._show(None)
        return root

    def on_pause(self) -> bool:
        self.save_open_work()
        return True

    def on_stop(self) -> None:
        self.save_open_work()

    def save_open_work(self) -> None:
        """Save the workout that is being typed in, because Android can end the app at any time after this."""
        self.manager.get_screen(routes.LOG).save_draft()

    def on_resume(self) -> None:
        """Draw again after another app was open. Android gives a new, empty surface, and Kivy draws only on changes."""
        # The first frame after a pause can be lost. Kivy's clock stood still during the pause, so delays are only
        # correct when they are counted from the first tick after it.
        Clock.schedule_once(self._draw_again)

    def _draw_again(self, _dt: float) -> None:
        for delay in (0, 0.1, 0.3, 1):
            Clock.schedule_once(lambda _dt: Window.canvas.ask_update(), delay)
        self.refresh_screen()  # The day can be another one now.

    # Navigation -----------------------------------------------------------------------------------------------------

    @property
    def current_screen(self) -> str:
        return self.manager.current

    def select_tab(self, tab_key: str) -> None:
        """A bottom-bar tap: shows that tab as it was left, or returns the shown tab to its root."""
        if self.nav.select_tab(tab_key):
            self._show(None)

    def open_screen(self, name: str, argument: object = "") -> None:
        """Opens a screen above the shown one, in the current tab. Some screens need an ``argument``."""
        if self.nav.push(routes.route(name, argument)):
            self._show("left")

    def replace_screen(self, name: str, argument: object = "") -> None:
        """Opens a screen in the place of the shown one, so Back does not return to it."""
        self.nav.back()
        self.open_screen(name, argument)

    def go_back(self) -> bool:
        """Back arrow or Android Back: the screen from which this one was opened, or Today from a tab root."""
        if self.nav.back():
            self._show("right")
            return True
        return False

    def go_home(self) -> None:
        self.nav.go_home()
        self._show(None)

    def _show(self, direction: str | None) -> None:
        name, argument = routes.split(self.nav.top)
        if not self.active_user_id and name in {tab.root for tab in TABS}:
            name = routes.WELCOME
        if direction is None:
            self.manager.transition = NoTransition()
        else:
            self.manager.transition = SlideTransition(direction=direction, duration=0.18)
        screen = self.manager.get_screen(name)
        if self.manager.current != name:
            self.manager.current_screen.leave()
        screen.show(argument)
        if self.manager.current == name:  # The same screen with another argument.
            screen.refresh()
        self.manager.current = name
        self.bottom_bar.selected = self.nav.current_tab
        # The tab bar gives its place to the workout and to the welcome screen.
        with_tabs = name not in (routes.WELCOME, routes.LOG)
        if with_tabs and self.bottom_bar.parent is None:
            self.root_box.add_widget(self.bottom_bar)
        elif not with_tabs and self.bottom_bar.parent is not None:
            self.root_box.remove_widget(self.bottom_bar)

    def refresh_screen(self) -> None:
        """Read the data of the shown screen again."""
        self.manager.current_screen.refresh()

    def _on_keyboard(self, window, key, *_args) -> bool:
        # Android Back (Escape on desktop). On Today's root it is not handled, so the app closes.
        if key != ANDROID_BACK_KEY or self.root is None:
            return False
        dialogs = [child for child in window.children if isinstance(child, ModalView)]
        if dialogs:
            dialogs[0].dismiss()
            return True
        return self.go_back()

    # People ---------------------------------------------------------------------------------------------------------

    def use_person(self, user_id: str) -> None:
        """Make ``user_id`` the active person. Every tab starts again at its root."""
        self.save_open_work()
        with self.open_data():
            store.set_active_person(user_id)
        self.load_person()
        self.nav = TabStacks()
        self._show(None)

    def load_person(self) -> None:
        """Read who used the app last."""
        person = store.active_person(self.database_path()) or {"user_id": "", "display_name": ""}
        self.active_user_id, self.active_name = person["user_id"], person["display_name"]

    # Database -------------------------------------------------------------------------------------------------------

    def database_path(self) -> str:
        """``$REPQUEST_DB_PATH`` when set, otherwise a file in the app's private data folder."""
        return os.environ.get(db.DB_PATH_ENV) or os.path.join(self.user_data_dir, "repquest_school.db")

    def open_data(self):
        """``with app.open_data():`` makes every team feature use the app's database, ready with all tables."""
        return features.open_data(self.database_path())

    def today(self) -> str:
        """The local day as ``YYYY-MM-DD``."""
        return date.today().isoformat()

    def summary(self) -> features.Summary:
        """The saved progress of the active person."""
        with self.open_data():
            return features.read_summary(self.active_user_id, self.today())

    def setup_database(self) -> bool:
        try:
            path = db.init_db(self.database_path())
            with closing(db.connect(path)) as conn:
                db.schema_version(conn)
            self.load_person()
        except Exception:  # The app must still open; the screens show that the data cannot be read.
            Logger.exception("RepQuestSchool: database setup failed")
            return False
        return True
