"""Acceptance test: Workout Logging, History, and Streaks. Owner: Judith Ilunga."""

import os
import tempfile
import unittest

from team.judith import workout_logger as logger

SETS = [{"exercise_id": "bench_press", "weight_kg": 40, "reps": 8}]


class WorkoutLoggerAcceptance(unittest.TestCase):
    def setUp(self):
        # Each test uses its own empty database
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(setattr, logger, "DB_PATH", logger.DB_PATH)
        logger.DB_PATH = os.path.join(folder.name, "test.db")

    def finish(self, day="2026-12-23"):
        return logger.finish_workout("demo_deniz", "workout_a", SETS, day)

    def test_finished_workout_a_gets_new_workout_id_in_history(self):
        """A finished Workout A appears in history with a new workout_id."""
        workout_id = self.finish()
        history = logger.workout_history("demo_deniz")
        self.assertEqual(history[0]["workout_id"], workout_id)
        self.assertEqual(history[0]["sets"], SETS)

    def test_second_workout_same_day_does_not_raise_streak(self):
        """Two workouts on the same day raise the streak only once."""
        self.assertNotEqual(self.finish(), self.finish())
        self.assertEqual(len(logger.workout_history("demo_deniz")), 2)
        self.assertEqual(logger.current_streak("demo_deniz", "2026-12-23"), 1)
