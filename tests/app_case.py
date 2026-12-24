"""The base class of all tests that use the app through its window. Without a display they are skipped."""

import os
import sys
import tempfile
import time
import unittest
from unittest import mock

HAS_DISPLAY = sys.platform in ("win32", "darwin") or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))

if HAS_DISPLAY:
    os.environ.setdefault("KIVY_NO_ARGS", "1")
    os.environ.setdefault("KIVY_NO_CONSOLELOG", "1")
    os.environ.setdefault("KIVY_HOME", tempfile.mkdtemp(prefix="kivy-home-"))

    from kivy.clock import Clock
    from kivy.core.window import Window
    from kivy.metrics import Metrics, dp
    from kivy.uix.modalview import ModalView
    from kivy.uix.textinput import TextInput

    from repquest import db, routes, store
    from repquest.app import RepQuestSchoolApp
    from repquest.ui.widgets import Text


def settle(widget, least=0.0):
    """Let the Kivy clock run until the layout has stopped changing. A fixed wait is too short on a busy computer."""
    start, still, last = time.monotonic(), 0, None
    while still < 8 or time.monotonic() - start < least:
        if time.monotonic() - start > 20:
            raise AssertionError("the layout did not settle")
        Clock.tick()
        now = [(tuple(w.pos), tuple(w.size)) for w in widget.walk(restrict=True)]
        still = still + 1 if now == last else 0
        last = now


@unittest.skipUnless(HAS_DISPLAY, "needs a desktop display for the Kivy window")
class AppCase(unittest.TestCase):
    """Starts the app with an empty temporary data folder, never the real one of this computer."""

    TODAY = "2026-12-24"  # A Thursday.

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        environment = mock.patch.dict(os.environ)
        environment.start()
        self.addCleanup(environment.stop)
        os.environ.pop(db.DB_PATH_ENV, None)
        self.folder = tmp.name
        self.app = self.start_app()

    def start_app(self):
        """A new start of the app with the same data folder."""
        case = self

        class TemporaryDataApp(RepQuestSchoolApp):
            user_data_dir = case.folder

            def today(self):
                return case.TODAY

        app = TemporaryDataApp()
        app.root = app.build()
        self.addCleanup(self.close, app)
        return app

    def close(self, app):
        self.close_dialogs()
        app.manager.get_screen(routes.LOG).forget_draft()
        Window.unbind(on_keyboard=app._on_keyboard)

    # What a person does ----------------------------------------------------------------------------------------------

    def join(self, name="Alex", goal=3):
        """Fill in the welcome screen."""
        welcome = self.app.manager.get_screen(routes.WELCOME)
        welcome.name_field.text = name
        welcome.goal.set_value(goal)
        self.tap(welcome.start_button)
        return self.app.active_user_id

    @staticmethod
    def tap(button):
        assert not button.disabled, "the button cannot be tapped"
        button.dispatch("on_release")

    def screen(self, name=None):
        return self.app.manager.get_screen(name or self.app.current_screen)

    def open(self, tab, *route):
        self.app.nav.current_tab = tab
        self.app.nav.current[1:] = []
        self.app._show(None)
        if route:
            self.app.open_screen(*route)
        return self.screen()

    @staticmethod
    def dialogs():
        return [child for child in Window.children if isinstance(child, ModalView)]

    def dialog(self):
        self.assertTrue(self.dialogs(), "no dialog is open")
        return self.dialogs()[0]

    def answer(self, button):
        """Tap a button of the open dialog."""
        dialog = self.dialog()
        self.tap(dialog.buttons[button])
        if dialog.parent and dialog._is_open is False:
            dialog.parent.remove_widget(dialog)

    def close_dialogs(self):
        for dialog in self.dialogs():
            dialog.dismiss(animation=False)
        for dialog in self.dialogs():
            Window.remove_widget(dialog)

    def texts(self, widget=None):
        """The text lines from top to bottom."""
        return [w.text for w in (widget or self.screen()).walk(restrict=True) if isinstance(w, Text) and w.text]

    def text(self, widget=None):
        return "\n".join(self.texts(widget))

    def log_workout(self, *sets, day=None):
        """Save a finished workout without the screen. A set is (exercise_id, weight, reps)."""
        from repquest import features

        with self.app.open_data():
            return features.finish_workout(
                self.app.active_user_id,
                [{"exercise_id": name, "weight_kg": float(weight), "reps": reps} for name, weight, reps in sets],
                day or self.TODAY, self.TODAY)

    # Checks ----------------------------------------------------------------------------------------------------------

    def assert_fits(self, widget, width=None):
        """No text is cut off or runs out of its place."""
        for item in widget.walk(restrict=True):
            if isinstance(item, Text) and item.text:
                self.assertLessEqual(item.texture_size[0], item.width + 1, item.text)
                self.assertLessEqual(item.texture_size[1], item.height + 1, item.text)
                if width:
                    left = item.to_window(item.x, item.y)[0]
                    self.assertGreaterEqual(left, -1, item.text)

    def at_scale(self, scale):
        """Use another font size of the phone until the test ends."""
        self.addCleanup(setattr, Metrics, "fontscale", Metrics.fontscale)
        Metrics.fontscale = scale


__all__ = ["AppCase", "HAS_DISPLAY", "settle"]
if HAS_DISPLAY:
    __all__ += ["Clock", "Metrics", "TextInput", "Window", "dp", "routes", "store"]
