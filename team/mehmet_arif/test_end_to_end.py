"""Acceptance test: Database and Integration. Owner: Mehmet Arif Yörük.

This test uses TEMPORARY stand-ins (``temporary_features.py``) for every team feature that is not ready. A pass shows
that the tables and the connected flow work. It does not show that the teammates' features are finished. When an owner's
function is ready, the same test runs with that function instead.
"""

# WHAT THIS FILE DOES: one big test of the complete flow, from the level test to the weekly leaderboard.
# It is the acceptance test: it proves the example in my assignment. Deniz and Ece both finish Workout A.
import tempfile
# unittest = Python's test tools, closing = close the database at the end, Path = file paths.
import unittest
from contextlib import closing
from pathlib import Path

# db = opens the database, integration = the flow that we test.
from repquest import db
from team.mehmet_arif import integration

# The IDs of the two demo people, the training day and the Monday of that week.
DENIZ, ECE = "demo_deniz", "demo_ece"
TRAINING_DATE = "2026-12-22"  # A Tuesday.
MONDAY = "2026-12-21"


# "End to end" means from the first step to the last step.
class EndToEndAcceptance(unittest.TestCase):
    def test_full_flow_with_two_demo_profiles(self):
        """Fresh database: both demo profiles go from level test to weekly leaderboard."""
        # Make a temporary folder. It is deleted after the test.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # The file does not exist yet. The flow must create it.
        path = Path(tmp.name) / "fresh.db"

        # Run the complete flow. All checks below look at this result.
        result = integration.run_demo_flow(path, TRAINING_DATE)

        # Check 1: the week starts on the correct Monday.
        self.assertEqual(result["week_start"], MONDAY)
        # Check 2: both people are in the result, and each one has their own workout ID.
        self.assertEqual(set(result["profiles"]), {DENIZ, ECE})
        self.assertNotEqual(result["profiles"][DENIZ]["workout_id"], result["profiles"][ECE]["workout_id"])
        # Check 3: look at each person.
        for user_id, profile in result["profiles"].items():
            with self.subTest(user_id=user_id):
                # The workout appears once in the profile's own history, with the nine sets of Workout A.
                self.assertEqual([(row["workout_id"], row["template_id"], row["set_count"])
                                  for row in profile["history"]], [(profile["workout_id"], "workout_a", 9)])
                # The workout gave some XP.
                self.assertGreater(profile["xp"], 0)
                # Both friends are on the leaderboard of this week with the XP of their workout.
                self.assertEqual({row["user_id"]: row["week_xp"] for row in profile["leaderboard"]},
                                 {name: other["xp"] for name, other in result["profiles"].items()})
                # Asking for XP again gives nothing.
                with integration.use_database(path):
                    self.assertEqual(integration.feature("award_workout_xp")(user_id, profile["workout_id"]), 0)

        # Check 4: open the database file and look at the saved rows directly.
        # The saved rows agree with the results: one workout, one XP award, a level and a plan for each profile.
        with closing(db.connect(path)) as conn:
            # JOIN puts each workout and its XP in one line.
            saved = conn.execute(
                """SELECT workouts.user_id, workouts.workout_id, xp_awards.xp, xp_awards.earned_date
                   FROM workouts JOIN xp_awards ON xp_awards.workout_id = workouts.workout_id"""
            ).fetchall()
            self.assertEqual({tuple(row) for row in saved},
                             {(user_id, profile["workout_id"], profile["xp"], TRAINING_DATE)
                              for user_id, profile in result["profiles"].items()})
            # There are exactly 2 workouts, one for each person.
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM workouts").fetchone()[0], 2)
            # Both people have a saved level and a saved plan.
            for table in ("fitness_levels", "plan_exercises"):
                users = conn.execute(f"SELECT DISTINCT user_id FROM {table}").fetchall()
                self.assertEqual({row["user_id"] for row in users}, {DENIZ, ECE}, table)


# This lets us run the file directly.
if __name__ == "__main__":
    unittest.main()
