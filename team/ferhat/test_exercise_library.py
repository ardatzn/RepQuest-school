"""Acceptance and detail tests: Exercise Library, Search, and Filters. Owner: Ferhat Altunel."""

import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from repquest import db
from repquest.contracts import MUSCLE_GROUPS
from repquest.demo_data import WORKOUT_A_EXERCISES
from team.ferhat.exercise_library import add_to_database, all_exercises, exercise_by_id, search_exercises
from team.mehmet_arif import integration


def names(*args, **kwargs):
    return [exercise.name for exercise in search_exercises(*args, **kwargs)]


class ExerciseLibraryAcceptance(unittest.TestCase):
    def test_search_press_finds_bench_press(self):
        """Searching "press" shows Bench Press."""
        self.assertIn("Bench Press", names("press"))
        self.assertTrue(all("press" in name.lower() for name in names("press")))

    def test_back_filter_shows_row_not_squat(self):
        """The back filter shows Dumbbell Row and hides Squat."""
        self.assertIn("Dumbbell Row", names(muscle_group="back"))
        self.assertNotIn("Squat", names(muscle_group="back"))


class LibraryTest(unittest.TestCase):
    def test_ids_and_names_are_unique(self):
        exercises = all_exercises()
        self.assertEqual(len({e.exercise_id for e in exercises}), len(exercises))
        self.assertEqual(len({e.name for e in exercises}), len(exercises))

    def test_every_muscle_group_has_five_exercises(self):
        for muscle in MUSCLE_GROUPS:
            self.assertEqual(len(search_exercises(muscle_group=muscle)), 5, muscle)

    def test_workout_a_exercises_are_unchanged(self):
        for exercise in WORKOUT_A_EXERCISES:
            self.assertEqual(exercise_by_id(exercise.exercise_id), exercise)
        self.assertIsNone(exercise_by_id("Bench Press"))

    def test_search_ignores_case_and_outer_spaces(self):
        self.assertEqual(names("  BENCH pr "), ["Bench Press"])
        self.assertEqual(names(""), [e.name for e in all_exercises()])
        self.assertEqual(names("no such exercise"), [])

    def test_search_and_filter_work_together(self):
        self.assertEqual(names("press", "shoulders"), ["Overhead Press"])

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


if __name__ == "__main__":
    unittest.main()
