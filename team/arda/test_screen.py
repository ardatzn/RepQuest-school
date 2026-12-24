"""Tests for the level test and plan screen. Owner: Arda Tözün.

They create a Kivy window, so they are skipped on a machine without a display, like ``tests/test_ui.py``.
"""

import unittest
from pathlib import Path
from unittest import mock

from tests.app_case import HAS_DISPLAY, AppCase, settle
from team.arda import plan_generator
from team.arda.assignment import ASSIGNMENT
from team.mehmet_arif import integration

if HAS_DISPLAY:
    from tests.app_case import dp
    from team.arda import screen as screen_module


class FitnessPlanScreenTest(AppCase):
    def setUp(self):
        super().setUp()
        self.user_id = self.join()
        self.level_test = self.open_test()

    def open_test(self):
        return self.open("training", ASSIGNMENT.screen_name)

    def enter(self, **answers):
        """Tap + or - until every answer is reached."""
        for key, value in answers.items():
            stepper = self.level_test.steppers[key]
            while stepper.value != value:
                before = stepper.value
                self.tap(stepper.plus if stepper.value < value else stepper.minus)
                self.assertNotEqual(stepper.value, before, "the answer cannot be reached")

    def create(self):
        self.tap(self.level_test.create_button)

    def plan_text(self):
        return self.text(self.level_test.result_box)

    def saved(self, user_id=None):
        with integration.use_database(Path(self.app.database_path())):
            user_id = user_id or self.user_id
            return plan_generator.saved_level(user_id), plan_generator.saved_plan(user_id)

    def test_starts_with_the_questions_and_no_plan(self):
        lines = self.texts()
        for question in plan_generator.QUESTIONS:
            self.assertIn(question.text, lines)
        self.assertEqual(self.plan_text(), "")
        self.assertEqual(self.level_test.create_button.label.text, screen_module.CREATE_TEXT)
        self.assertEqual(self.saved(), (None, []))

    def test_training_days_start_at_the_weekly_goal(self):
        self.assertEqual(self.level_test.steppers["training_days"].value, 3)

    def test_acceptance_example_with_taps(self):
        """20 push-ups, 30 squats, a 60-second plank and 3 days, entered twice, give the same saved plan."""
        self.enter(push_ups=20, squats=30, plank_seconds=60, training_days=3)
        self.create()
        first, text = self.saved(), self.plan_text()
        self.assertEqual(first[0], "intermediate")
        self.assertEqual({item["day_number"] for item in first[1]}, {1, 2, 3})
        for expected in ("Intermediate", "3 sets of about 10 reps", "Bench Press"):
            self.assertIn(expected, text)
        self.create()
        self.answer("Replace")
        self.assertEqual((self.saved(), self.plan_text()), (first, text))

    def test_a_plan_is_only_replaced_after_a_question(self):
        self.create()
        before = self.saved()
        self.enter(push_ups=40, squats=60, plank_seconds=120)
        self.assertEqual(self.level_test.create_button.label.text, screen_module.REPLACE_TEXT)
        self.create()
        self.assertEqual(self.saved(), before)
        self.answer("Cancel")
        self.assertEqual(self.saved(), before)
        self.create()
        self.answer("Replace")
        self.assertEqual(self.saved()[0], "advanced")

    def test_answers_stay_between_their_limits(self):
        for key, stepper in self.level_test.steppers.items():
            for button, limit in ((stepper.minus, stepper.minimum), (stepper.plus, stepper.maximum)):
                for _ in range(120):
                    self.tap(button)
                with self.subTest(question=key, limit=limit):
                    self.assertEqual(stepper.value, limit)
        self.level_test.steppers["training_days"].set_value(1)
        self.assertEqual(self.level_test.steppers["training_days"].answer.text, "1 day")

    def test_plan_is_still_there_after_opening_the_screen_again(self):
        self.enter(training_days=5)
        self.create()
        text = self.plan_text()
        self.open_test()
        self.assertEqual(self.plan_text(), text)
        self.assertEqual(self.level_test.steppers["training_days"].value, 5)

    def test_every_person_has_their_own_plan(self):
        self.enter(push_ups=30, squats=40, plank_seconds=90)
        self.create()
        second = self.join("Sam")
        self.assertNotEqual(second, self.user_id)
        self.open_test()
        self.assertEqual(self.plan_text(), "")
        for question in plan_generator.QUESTIONS[:3]:
            self.assertEqual(self.level_test.answers()[question.key], question.start)
        self.create()
        self.assertEqual((self.saved()[0], self.saved(second)[0]), ("advanced", "beginner"))

    def test_failed_save_shows_a_message_and_keeps_the_old_plan(self):
        self.create()
        before = self.saved()
        with mock.patch.object(integration, "save_level_and_plan", side_effect=RuntimeError("disk problem")):
            self.create()
            self.answer("Replace")
        self.assertEqual(self.level_test.message.text, screen_module.SAVE_ERROR)
        self.assertEqual(self.saved(), before)

    def test_unreadable_database_shows_a_message(self):
        with mock.patch.object(integration, "prepare_database", side_effect=RuntimeError("broken file")):
            self.level_test.refresh()
        self.assertEqual(self.level_test.message.text, screen_module.LOAD_ERROR)

    def test_nothing_is_cut_off_on_a_small_phone(self):
        for scale in (1.0, 2.0):
            with self.subTest(font_scale=scale):
                self.at_scale(scale)
                screen = screen_module.FitnessPlanScreen(name=f"small_{scale}", size=(dp(320), dp(500)))
                screen.on_pre_enter()
                settle(screen)  # A person sees the finished screen before tapping the button.
                screen.create_plan()
                settle(screen, least=0.3)  # The scroll starts after 0.1 seconds.
                self.assert_fits(screen)
                # The start of the plan is at the top of the view.
                box, view = screen.result_box, screen._scroll
                self.assertAlmostEqual(box.to_window(box.x, box.top)[1], view.to_window(view.x, view.top)[1], delta=2)


if __name__ == "__main__":
    unittest.main()
