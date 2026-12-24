"""Acceptance and detail tests: Exercise Library, Search, and Filters. Owner: Ferhat Altunel."""

import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from repquest import db, features, stats
from repquest.contracts import MUSCLE_GROUPS
from repquest.demo_data import WORKOUT_A_EXERCISES
from team.arda import plan_generator
from team.ferhat import exercise_library
from team.ferhat.exercise_library import add_to_database, all_exercises, exercise_by_id, search_exercises
from team.mehmet_arif import integration

NEW_IDS = ["lunge", "shoulder_press", "triceps_dip", "plank", "crunch"]  # From pull request 6.


def names(*args, **kwargs):
    return [exercise.name for exercise in search_exercises(*args, **kwargs)]


class ExerciseLibraryAcceptance(unittest.TestCase):
    def test_search_press_finds_bench_press(self):
        """Searching "press" shows Bench Press."""
        self.assertIn("bench_press", [e.exercise_id for e in search_exercises("PRESS")])
        self.assertTrue(all("press" in name.lower() for name in names("press")))

    def test_back_filter_shows_row_not_squat(self):
        """The back filter shows Dumbbell Row and hides Squat."""
        ids = [e.exercise_id for e in search_exercises(muscle_group="back")]
        self.assertIn("dumbbell_row", ids)
        self.assertNotIn("squat", ids)

    def test_exercise_ids_are_unique(self):
        ids = [e.exercise_id for e in all_exercises()]
        self.assertEqual(len(ids), len(set(ids)))


class LibraryTest(unittest.TestCase):
    def test_names_are_unique(self):
        exercises = all_exercises()
        self.assertEqual(len({e.name for e in exercises}), len(exercises))

    def test_every_muscle_group_has_at_least_five_exercises(self):
        self.assertEqual(len(all_exercises()), 35)
        for muscle in MUSCLE_GROUPS:
            self.assertGreaterEqual(len(search_exercises(muscle_group=muscle)), 5, muscle)

    def test_new_exercises_are_at_the_end(self):
        self.assertEqual([e.exercise_id for e in all_exercises()][-len(NEW_IDS):], NEW_IDS)

    def test_workout_a_exercises_are_unchanged(self):
        for exercise in WORKOUT_A_EXERCISES:
            self.assertEqual(exercise_by_id(exercise.exercise_id), exercise)
        self.assertIsNone(exercise_by_id("Bench Press"))

    def test_search_ignores_case_and_outer_spaces(self):
        self.assertEqual(names("  BENCH pr "), ["Bench Press"])
        self.assertEqual(names(""), [e.name for e in all_exercises()])
        self.assertEqual(names("no such exercise"), [])

    def test_search_and_filter_work_together(self):
        self.assertEqual(names("press", "shoulders"), ["Overhead Press", "Shoulder Press"])

    def test_filter_uses_only_the_main_muscle(self):
        self.assertNotIn("Romanian Deadlift", names(muscle_group="back"))  # It also trains the back.

    def test_unknown_muscle_group_is_rejected(self):
        with self.assertRaises(ValueError):
            search_exercises(muscle_group="Back")

    def test_library_is_added_to_the_database_once(self):
        with tempfile.TemporaryDirectory() as folder, integration.use_database(Path(folder) / "school.db"):
            integration.prepare_database()
            for _ in range(2):
                with closing(db.connect()) as conn, conn:
                    add_to_database(conn)
            with closing(db.connect()) as conn:
                saved = [tuple(row) for row in conn.execute(
                    "SELECT exercise_id, name, primary_muscle FROM exercises ORDER BY rowid")]
                secondary = {tuple(row) for row in conn.execute("SELECT * FROM exercise_secondary_muscles")}
        self.assertEqual(saved, [(e.exercise_id, e.name, e.primary_muscle) for e in all_exercises()])
        self.assertEqual(secondary, {(e.exercise_id, muscle) for e in all_exercises() for muscle in e.secondary_muscles})


class UpdateTest(unittest.TestCase):
    """A database of version 2.0.0, which has the first 30 exercises, is opened by this version."""

    USER, DAY = "demo_deniz", "2026-12-23"

    def open(self, path, library):
        with patch.object(exercise_library, "LIBRARY", library), features.open_data(path):
            with closing(db.connect()) as conn:
                ids = [row["exercise_id"] for row in conn.execute("SELECT exercise_id FROM exercises ORDER BY rowid")]
            yield ids

    def test_saved_plan_and_workout_stay_and_new_exercises_can_be_used(self):
        sets = [{"exercise_id": name, "weight_kg": 40.0, "reps": 8} for name in ("overhead_press", "walking_lunge")]
        new_sets = [{"exercise_id": name, "weight_kg": 0.0, "reps": 30} for name in NEW_IDS]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "school.db"
            for old_ids in self.open(path, exercise_library.LIBRARY[:-len(NEW_IDS)]):
                self.assertEqual(len(old_ids), 30)
                plan = plan_generator.generate_plan(self.USER, "intermediate", 3)
                integration.save_level_and_plan(self.USER, "intermediate", plan, self.DAY)
                features.finish_workout(self.USER, sets, self.DAY, self.DAY)
                before = features.read_summary(self.USER, self.DAY)
            for ids in self.open(path, exercise_library.LIBRARY):
                self.assertEqual(ids, old_ids + NEW_IDS)
                self.assertEqual(features.read_summary(self.USER, self.DAY), before)
                self.assertEqual(plan_generator.generate_plan(self.USER, "intermediate", 3), plan)
                plan_generator.save_day(self.USER, 1, [{"exercise_id": name, "set_count": 2} for name in NEW_IDS])
                result = features.finish_workout(self.USER, new_sets, self.DAY, self.DAY)
                self.assertEqual(result.xp, 10 * len(NEW_IDS))
                self.assertEqual([item["exercise_id"] for item in result.after.plan_days()[1]], NEW_IDS)
                self.assertLessEqual(set(NEW_IDS), {e.exercise_id for e in stats.trained_exercises(result.after.history)})


if __name__ == "__main__":
    unittest.main()
