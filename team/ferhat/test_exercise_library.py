"""Acceptance test: Exercise Library, Search, and Filters. Owner: Ferhat Altunel."""

import unittest

from team.ferhat.exercise_library import all_exercises, search_exercises


class ExerciseLibraryAcceptance(unittest.TestCase):
    def test_search_press_finds_bench_press(self):
        """Searching "press" shows Bench Press."""
        self.assertIn("bench_press", [e.exercise_id for e in search_exercises("PRESS")])

    def test_back_filter_shows_row_not_squat(self):
        """The back filter shows Dumbbell Row and hides Squat."""
        ids = [e.exercise_id for e in search_exercises(muscle_group="back")]
        self.assertIn("dumbbell_row", ids)
        self.assertNotIn("squat", ids)

    def test_exercise_ids_are_unique(self):
        ids = [e.exercise_id for e in all_exercises()]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
