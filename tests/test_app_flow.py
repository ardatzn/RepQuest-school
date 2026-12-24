"""The finished app as a person uses it: taps on the real screens, from the level test to the weekly leaderboard.

These tests create a Kivy window, so they are skipped on a machine without a display, like ``test_ui.py``.
"""

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HAS_DISPLAY = sys.platform in ("win32", "darwin") or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))

if HAS_DISPLAY:
    os.environ.setdefault("KIVY_NO_ARGS", "1")
    os.environ.setdefault("KIVY_NO_CONSOLELOG", "1")
    os.environ.setdefault("KIVY_HOME", tempfile.mkdtemp(prefix="kivy-home-"))

    from kivy.clock import Clock
    from kivy.metrics import Metrics, dp
    from kivy.uix.label import Label
    from kivy.uix.textinput import TextInput

    from repquest import db, features
    from repquest.app import RepQuestSchoolApp
    from repquest.team_registry import ARDA, DURU, FERHAT, JUDITH, KELVIN, screen_classes
    from repquest.ui.widgets import Text
    from team.duru import gamification
    from team.kelvin import social
    from team.mehmet_arif import integration

DENIZ, ECE = "demo_deniz", "demo_ece"
TODAY, MONDAY = "2026-12-24", "2026-12-21"


def texts_of(widget):
    return "\n".join(w.text for w in widget.walk(restrict=True) if isinstance(w, Text))


def settle(screen):
    """Run the Kivy clock until the layout has stopped changing."""
    start, frames_without_change, last = time.monotonic(), 0, None
    while frames_without_change < 20:
        if time.monotonic() - start > 20:
            raise AssertionError("the layout did not settle")
        Clock.tick()
        now = [(tuple(w.pos), tuple(w.size)) for w in screen.walk(restrict=True)]
        frames_without_change = frames_without_change + 1 if now == last else 0
        last = now


@unittest.skipUnless(HAS_DISPLAY, "needs a desktop display for the Kivy window")
class AppFlowTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        environment = mock.patch.dict(os.environ)
        environment.start()
        self.addCleanup(environment.stop)
        os.environ.pop(db.DB_PATH_ENV, None)

        class TemporaryDataApp(RepQuestSchoolApp):
            user_data_dir = tmp.name

            def today(self):
                return TODAY

        self.app = TemporaryDataApp()
        self.app.root = self.app.build()

    def open(self, assignment):
        self.app.go_home()
        self.app.open_screen(assignment.screen_name)
        return self.app.manager.get_screen(assignment.screen_name)

    def tap(self, button):
        button.dispatch("on_release")

    def log_workout(self, sets):
        screen = self.open(JUDITH)
        for name, weight, reps in sets:
            screen.exercise.text, screen.weight.text, screen.reps.text = name, str(weight), str(reps)
            self.tap(screen.add_button)
        self.tap(screen.finish_button)
        return screen

    def log_workout_a(self):
        return self.log_workout([(name, 40, 10) for name in ("Bench Press", "Dumbbell Row", "Squat") for _ in range(3)])

    def home(self):
        self.app.go_home()
        return texts_of(self.app.manager.get_screen("home"))

    # The whole flow --------------------------------------------------------------------------------------------------

    def test_level_test_to_leaderboard_for_both_profiles(self):
        for _ in range(5):
            self.tap(self.open(ARDA).steppers["push_ups"].plus)
        self.tap(self.open(ARDA).create_button)
        self.assertIn("Intermediate", self.home())

        self.assertIn("Workout saved · +90 XP", texts_of(self.log_workout_a()))
        home = self.home()
        for expected in ("Game level 1", "90 / 100 XP", "1 training day in a row"):
            self.assertIn(expected, home)

        friends = self.open(KELVIN)
        self.tap(friends.friend_buttons[ECE])
        self.assertIn("Request sent", texts_of(friends))
        self.app.active_user_id = ECE
        self.assertIn("Deniz (demo) sent you a friend request.", texts_of(friends))
        self.tap(friends.friend_buttons[DENIZ])
        self.assertIn("You and Deniz (demo) are friends.", texts_of(friends))
        self.assertIn("Not tested yet", self.home())

        self.log_workout_a()
        self.assertIn("Workout saved · +10 XP", texts_of(self.log_workout([("Pull-Up", 0, 5)])))
        board = texts_of(self.open(KELVIN).board_box)
        self.assertIn("1. Ece (demo) · You\n100 XP", board)
        self.assertIn("2. Deniz (demo)\n90 XP", board)
        self.assertIn("Game level 2", self.home())

    # Single screens --------------------------------------------------------------------------------------------------

    def test_library_search_and_filter(self):
        screen = self.open(FERHAT)
        self.assertIn("30 OF 30 EXERCISES", texts_of(screen))
        screen.search.text = "press"
        self.assertIn("Bench Press", texts_of(screen.results))
        screen.search.text = ""
        self.tap(screen.filters.buttons["back"])
        found = texts_of(screen.results)
        self.assertIn("Dumbbell Row", found)
        self.assertNotIn("Squat", found)
        self.assertIn("5 OF 30 EXERCISES", texts_of(screen))
        screen.search.text = "zzz"
        self.assertIn("No exercise matches", texts_of(screen.results))

    def test_full_library_gives_a_varied_plan(self):
        screen = self.open(ARDA)
        self.tap(screen.create_button)
        with integration.use_database(self.app.database_path()):
            from team.arda.plan_generator import saved_plan
            plan = saved_plan(DENIZ)
        self.assertEqual(len(plan), 9)
        self.assertEqual(len({item["exercise_id"] for item in plan}), 9)

    def test_workout_needs_valid_sets(self):
        screen = self.open(JUDITH)
        self.tap(screen.finish_button)
        self.assertIn("Add at least one set first", texts_of(screen))
        for weight, reps in (("", ""), ("40", ""), ("-5", "8"), ("40", "0")):
            screen.weight.text, screen.reps.text = weight, reps
            self.tap(screen.add_button)
        self.assertEqual(screen.pending, [])
        self.assertIn("No workouts yet.", texts_of(screen))

    def test_template_is_saved_only_for_workout_a(self):
        self.log_workout([("Squat", 60, 5)])
        screen = self.log_workout_a()
        history = texts_of(screen.history)
        self.assertLess(history.index("Workout A"), history.index("Own workout"))
        self.assertIn("Squat: 60 kg × 5", history)
        self.assertIn("Bench Press: 40 kg × 10, 40 kg × 10, 40 kg × 10", history)
        self.assertIn("1 training day in a row", texts_of(screen))

    def test_failed_save_keeps_the_sets(self):
        screen = self.open(JUDITH)
        screen.weight.text, screen.reps.text = "40", "8"
        self.tap(screen.add_button)
        with mock.patch.object(integration, "complete_workout", side_effect=RuntimeError("disk problem")):
            self.tap(screen.finish_button)
        self.assertIn("could not be saved", texts_of(screen))
        self.assertEqual(len(screen.pending), 1)
        self.tap(screen.finish_button)
        self.assertIn("Workout saved · +10 XP", texts_of(screen))

    def test_empty_workout_leaves_no_gap(self):
        screen = self.open(JUDITH)
        settle(screen)
        self.assertEqual(screen.pending_box.height, 0)

    def test_app_draws_again_after_another_app(self):
        draws = []
        with mock.patch("repquest.app.Window") as window:
            window.canvas.ask_update.side_effect = lambda: draws.append(time.monotonic())
            time.sleep(1.2)  # A pause: the clock stands still, and the delays must not be counted from before it.
            self.app.on_resume()
            end = time.monotonic() + 1.3
            while time.monotonic() < end:
                Clock.tick()
        self.assertEqual(len(draws), 4)
        self.assertGreater(draws[-1] - draws[0], 0.8)

    def test_changing_the_profile_starts_an_empty_workout(self):
        screen = self.open(JUDITH)
        screen.weight.text, screen.reps.text = "40", "8"
        self.tap(screen.add_button)
        self.app.active_user_id = ECE
        self.assertEqual(screen.pending, [])
        self.assertIn("No sets yet", texts_of(screen))

    def test_avatar_changes_with_the_game_level(self):
        for _ in range(3):  # 270 XP
            self.log_workout_a()
        screen = self.open(DURU)
        self.assertEqual(screen.stage_text.text, "Athlete")
        self.assertIn("270 XP in total", texts_of(screen))
        self.assertEqual(texts_of(screen.award_box).count("+90 XP"), 3)
        self.app.select_tab("hero")
        self.assertIn("Game level 3\nAthlete", texts_of(self.app.manager.get_screen("hero")))

    def test_leaderboard_weeks(self):
        self.log_workout_a()
        screen = self.open(KELVIN)
        self.assertIn(f"Week of Monday {MONDAY} (this week)", texts_of(screen))
        self.assertIn("90 XP", texts_of(screen.board_box))
        self.tap(screen.previous_button)
        self.assertIn("Week of Monday 2026-12-14", texts_of(screen))
        self.assertIn("0 XP", texts_of(screen.board_box).split("\n"))
        self.assertEqual(self.open(KELVIN).week_start, MONDAY)

    def test_broken_features_show_a_message_and_the_app_stays_open(self):
        for assignment, module, name in ((DURU, gamification, "total_xp"), (KELVIN, social, "weekly_leaderboard"),
                                         (JUDITH, integration, "prepare_database")):
            with self.subTest(screen=assignment.key), mock.patch.object(module, name, side_effect=RuntimeError("bug")):
                self.assertIn("Error:", texts_of(self.open(assignment)))
                self.assertIn("Game level 1", self.home())

    def test_text_fits_on_a_small_phone(self):
        self.log_workout_a()
        self.addCleanup(setattr, Metrics, "fontscale", Metrics.fontscale)
        for scale in (1.0, 2.0):
            Metrics.fontscale = scale
            for screen_class in screen_classes():
                with self.subTest(font_scale=scale, screen=screen_class.__name__):
                    screen = screen_class(name=f"{screen_class.__name__}_{scale}", size=(dp(320), dp(500)))
                    screen.on_pre_enter()
                    settle(screen)
                    for text in (w for w in screen.walk(restrict=True) if isinstance(w, Text)):
                        self.assertLessEqual(text.texture_size[0], text.width + 1, text.text)
                        self.assertLessEqual(text.texture_size[1], text.height + 2 * (text.outline_width or 0) + 1,
                                             text.text)
                        self.assertGreaterEqual(text.x, 0, text.text)
                        self.assertLessEqual(text.right, dp(320), text.text)
                    for field in (w for w in screen.walk(restrict=True) if isinstance(w, TextInput)):
                        self.assertGreaterEqual(field.height, field.line_height)
                        hint = Label(text=field.hint_text, font_name=field.font_name, font_size=field.font_size)
                        hint.texture_update()
                        if scale == 1.0:
                            self.assertLessEqual(hint.texture_size[0], field.width - dp(24), field.hint_text)


@unittest.skipUnless(HAS_DISPLAY, "repquest.features is tested together with the app")
class SummaryTest(unittest.TestCase):
    def test_summary_only_reads(self):
        with tempfile.TemporaryDirectory() as folder:
            path = db.init_db(Path(folder) / "school.db")
            self.assertEqual(features.read_summary(path, DENIZ, TODAY), features.NEW_PROFILE)
            conn = db.connect(path)
            self.assertEqual(db.table_names(conn), ["schema_meta"])
            conn.close()


if __name__ == "__main__":
    unittest.main()
