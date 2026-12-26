"""Detail tests for the integration flow and the temporary stand-ins. Owner: Mehmet Arif Yörük.

The stand-in tests call ``temporary_features`` directly. Delete them together with the stand-in they test.
"""

# WHAT THIS FILE DOES: it tests the steps of the flow (integration.py) and the temporary functions. There are 22 tests.
# "mock.patch" is used in some tests. It replaces a real function with a fake one, only during the test.
import os
# sqlite3 = the database errors, unittest = Python's test tools, mock = fake functions, Path = file paths.
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

# db = opens the database. The next line imports my three files that we test here.
from repquest import db
from team.mehmet_arif import integration, schema, temporary_features

# The IDs of the two demo people, and four dates around one week.
DENIZ, ECE = "demo_deniz", "demo_ece"
SUNDAY_BEFORE, MONDAY, SUNDAY, MONDAY_AFTER = "2026-12-20", "2026-12-21", "2026-12-27", "2026-12-28"


# A fake function that looks like an unfinished starter function.
def unfinished(*args):
    raise NotImplementedError("not built yet")


# The base class with small helper functions.
class FlowTestCase(unittest.TestCase):
    # Before every test: a new temporary folder and a new database with the starting data.
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        # This is the same as "with use_database(...)", but it stays active until the end of the test.
        database = integration.use_database(self.folder / "school.db")
        database.__enter__()
        self.addCleanup(database.__exit__, None, None, None)
        integration.prepare_database()

    # Helper: run a SELECT and return the rows.
    def rows(self, sql, *parameters):
        with closing(db.connect()) as conn:
            return [tuple(row) for row in conn.execute(sql, parameters)]

    # Helper: finish Workout A for one person on one day.
    def finish(self, user_id=DENIZ, day=MONDAY, sets=None):
        return temporary_features.finish_workout(user_id, "workout_a", sets or integration.demo_sets(), day)

    # Helper: finish a workout and also give its XP.
    def finish_with_xp(self, user_id, day):
        return temporary_features.award_workout_xp(user_id, self.finish(user_id, day))

    # Helper: the leaderboard as short pairs of person and XP.
    def ranking(self, user_id, week_start=MONDAY):
        return [(row["user_id"], row["week_xp"])
                for row in temporary_features.weekly_leaderboard(user_id, week_start)]


# GROUP 1: saving a workout.
class TemporaryWorkoutTest(FlowTestCase):
    # ALL OR NOTHING: 9 good sets and 1 bad set. Nothing is saved, not even the workout.
    def test_one_bad_set_saves_nothing(self):
        for bad in ({"exercise_id": "squat", "weight_kg": 40, "reps": 0},
                    {"exercise_id": "unknown", "weight_kg": 40, "reps": 10}):
            with self.subTest(bad=bad):
                with self.assertRaises(sqlite3.IntegrityError):
                    self.finish(sets=[*integration.demo_sets(), bad])
                self.assertEqual(self.rows("SELECT * FROM workouts"), [])
                self.assertEqual(self.rows("SELECT * FROM workout_sets"), [])

    # A workout without sets is refused.
    def test_workout_without_sets_is_rejected(self):
        with self.assertRaises(ValueError):
            temporary_features.finish_workout(DENIZ, "workout_a", [], MONDAY)
        self.assertEqual(self.rows("SELECT * FROM workouts"), [])

    # The history shows only your own workouts, and the newest is first.
    def test_history_is_newest_first_and_only_your_own(self):
        older, newer = self.finish(day=MONDAY), self.finish(day=SUNDAY)
        self.finish(ECE)
        history = temporary_features.workout_history(DENIZ)
        self.assertEqual([row["workout_id"] for row in history], [newer, older])


# GROUP 2: XP.
class TemporaryXpTest(FlowTestCase):
    # The first time gives 90 XP and the second time gives 0. Only one row is saved.
    def test_second_request_gives_zero(self):
        workout_id = self.finish()
        self.assertEqual(temporary_features.award_workout_xp(DENIZ, workout_id), 90)
        self.assertEqual(temporary_features.award_workout_xp(DENIZ, workout_id), 0)
        self.assertEqual(self.rows("SELECT workout_id, xp, earned_date FROM xp_awards"), [(workout_id, 90, MONDAY)])

    # Ece cannot get XP for a workout of Deniz.
    def test_xp_for_another_persons_workout_is_rejected(self):
        with self.assertRaises(ValueError):
            temporary_features.award_workout_xp(ECE, self.finish(DENIZ))
        self.assertEqual(self.rows("SELECT * FROM xp_awards"), [])


# GROUP 3: friends and the weekly leaderboard.
class TemporaryLeaderboardTest(FlowTestCase):
    # Helper: Deniz asks and Ece accepts.
    def become_friends(self):
        temporary_features.send_friend_request(DENIZ, ECE)
        temporary_features.accept_friend_request(ECE, DENIZ)

    # Only the workouts from Monday to Sunday count. Ece has two (180 XP) and Deniz has one (90 XP).
    def test_only_xp_from_monday_to_sunday_counts(self):
        self.become_friends()
        for user_id, day in ((DENIZ, SUNDAY_BEFORE), (DENIZ, SUNDAY_BEFORE), (DENIZ, MONDAY),
                             (ECE, MONDAY), (ECE, SUNDAY), (DENIZ, MONDAY_AFTER), (DENIZ, MONDAY_AFTER)):
            self.finish_with_xp(user_id, day)
        self.assertEqual(self.ranking(DENIZ), [(ECE, 180), (DENIZ, 90)])
        self.assertEqual(self.ranking(ECE), [(ECE, 180), (DENIZ, 90)])

    # A friend without XP is still in the list, with 0.
    def test_friend_without_xp_is_shown_with_zero(self):
        self.become_friends()
        self.finish_with_xp(ECE, MONDAY)
        self.assertEqual(self.ranking(DENIZ), [(ECE, 90), (DENIZ, 0)])

    # People who are not friends, and requests that are still waiting, are not shown.
    def test_pending_requests_and_strangers_are_not_shown(self):
        with closing(db.connect()) as conn, conn:
            conn.execute("INSERT INTO profiles (user_id, display_name) VALUES ('demo_third', 'Third (demo)')")
        self.finish_with_xp("demo_third", MONDAY)
        temporary_features.send_friend_request(DENIZ, ECE)
        self.assertEqual(self.ranking(DENIZ), [(DENIZ, 0)])
        self.assertEqual(self.ranking(ECE), [(ECE, 0)])
        # After Ece accepts, both are in the list.
        temporary_features.accept_friend_request(ECE, DENIZ)
        self.assertEqual(self.ranking(DENIZ), [(DENIZ, 0), (ECE, 0)])

    # You cannot accept your own request. Only the person who was asked can do it.
    def test_sender_cannot_accept_their_own_request(self):
        temporary_features.send_friend_request(DENIZ, ECE)
        with self.assertRaises(ValueError):
            temporary_features.accept_friend_request(DENIZ, ECE)
        self.assertEqual(self.rows("SELECT status FROM friendships"), [("pending",)])

    # The week must start on a Monday. A Sunday is refused.
    def test_week_must_start_on_monday(self):
        with self.assertRaises(ValueError):
            temporary_features.weekly_leaderboard(DENIZ, SUNDAY)


# GROUP 4: the flow itself.
class IntegrationTest(FlowTestCase):
    # week_start() must find the correct Monday for four different days.
    def test_week_start_is_the_monday(self):
        self.assertEqual(
            [integration.week_start(day) for day in (SUNDAY_BEFORE, MONDAY, SUNDAY, MONDAY_AFTER)],
            ["2026-12-14", MONDAY, MONDAY, MONDAY_AFTER],
        )

    # A new level test replaces the old level and the old plan.
    def test_new_level_test_replaces_the_old_plan(self):
        for level, days in (("beginner", 3), ("intermediate", 1)):
            plan = temporary_features.generate_plan(DENIZ, level, days)
            integration.save_level_and_plan(DENIZ, level, plan, MONDAY)
        self.assertEqual(self.rows("SELECT user_id, fitness_level FROM fitness_levels"), [(DENIZ, "intermediate")])
        self.assertEqual(self.rows("SELECT DISTINCT day_number FROM plan_exercises"), [(1,)])

    # If the new plan is wrong, the old level and plan stay. This is the transaction again.
    def test_invalid_plan_keeps_the_old_level_and_plan(self):
        plan = temporary_features.generate_plan(DENIZ, "beginner", 1)
        integration.save_level_and_plan(DENIZ, "beginner", plan, MONDAY)
        with self.assertRaises(sqlite3.IntegrityError):
            integration.save_level_and_plan(DENIZ, "advanced", [{**plan[0], "exercise_id": "unknown"}], MONDAY)
        self.assertEqual(self.rows("SELECT fitness_level FROM fitness_levels"), [("beginner",)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM plan_exercises"), [(3,)])

    # THE EXCHANGE: with an unfinished function the flow uses the temporary one, and with a finished one the real one.
    def test_owner_function_replaces_the_stand_in_when_ready(self):
        def built(user_id, workout_id):
            return 5

        with mock.patch("team.duru.gamification.award_workout_xp", unfinished):
            self.assertIs(integration.feature("award_workout_xp"), temporary_features.award_workout_xp)
        with mock.patch("team.duru.gamification.award_workout_xp", built):
            self.assertIs(integration.feature("award_workout_xp"), built)
            _, xp = integration.complete_workout(DENIZ, "workout_a", integration.demo_sets(), MONDAY)
        self.assertEqual(xp, 5)

    # If a finished function has a bug, we must see the error. The flow must not hide it.
    def test_error_in_a_ready_function_is_not_hidden(self):
        def broken(user_id, workout_id):
            raise KeyError("bug in the real feature")

        with mock.patch("team.duru.gamification.award_workout_xp", broken), self.assertRaises(KeyError):
            integration.complete_workout(DENIZ, "workout_a", integration.demo_sets(), MONDAY)

    # The three words "ready", "temporary" and "not ready" must be correct.
    def test_status_shows_temporary_and_missing_features(self):
        # All owner functions are replaced by unfinished ones, so this test still holds when the team adds code.
        # Replace all 13 team functions with unfinished ones, only during this test.
        for name, module in integration.FEATURES.items():
            patcher = mock.patch(f"{module}.{name}", unfinished, create=True)
            patcher.start()
            self.addCleanup(patcher.stop)
        states = {item["name"]: item["state"] for item in integration.feature_status()}
        missing = {"game_level", "avatar_stage", "current_streak", "all_exercises", "search_exercises"}
        self.assertEqual(states, {name: "not ready" if name in missing else "temporary"
                                  for name in integration.FEATURES})
        # A feature that is not ready and has no temporary function gives a clear error.
        with self.assertRaises(RuntimeError):
            integration.feature("avatar_stage")
        # Now one feature is "finished", so its state must change to "ready".
        with mock.patch("team.duru.gamification.avatar_stage", lambda level: "stage"):
            states = {item["name"]: item["state"] for item in integration.feature_status()}
        self.assertEqual(states["avatar_stage"], "ready")

    # Each feature must show the correct owner.
    def test_status_names_the_owner(self):
        owners = {item["name"]: item["owner"] for item in integration.feature_status()}
        self.assertEqual(owners["finish_workout"], "Judith Ilunga")
        self.assertEqual(owners["weekly_leaderboard"], "Kelvin Chukwukelu")

    # The demo must refuse a file that already exists, so real data is safe.
    def test_demo_flow_refuses_an_existing_file(self):
        # Save one workout, copy the rows, and check that the rows are the same after the refused demo.
        self.finish()
        before = self.rows("SELECT * FROM workouts")
        with self.assertRaises(FileExistsError):
            integration.run_demo_flow(self.folder / "school.db", MONDAY)
        self.assertEqual(self.rows("SELECT * FROM workouts"), before)

    # The row numbers on my screen must be the real numbers.
    def test_table_counts_follow_the_saved_rows(self):
        counts = integration.table_counts()
        self.assertEqual(list(counts), list(schema.TABLES))
        self.assertEqual({table: count for table, count in counts.items() if count},
                         {"profiles": 2, "exercises": 3, "exercise_secondary_muscles": 4, "workout_templates": 1,
                          "template_exercises": 3})
        # After one workout: 1 row in workouts and 9 rows in workout_sets.
        self.finish()
        counts = integration.table_counts()
        self.assertEqual((counts["workouts"], counts["workout_sets"]), (1, 9))

    # After the demo, no file is left and the real database has no new workout.
    def test_temporary_demo_leaves_no_files(self):
        before = sorted(self.folder.iterdir())
        result = integration.run_temporary_demo(self.folder, MONDAY)
        self.assertEqual([profile["xp"] > 0 for profile in result["profiles"].values()], [True, True])
        self.assertEqual(sorted(self.folder.iterdir()), before)
        self.assertEqual(self.rows("SELECT * FROM workouts"), [])

    # The same, but now the demo fails in the middle. The temporary files are still deleted.
    def test_failed_temporary_demo_leaves_no_files(self):
        before = sorted(self.folder.iterdir())
        with mock.patch.object(integration, "complete_workout", side_effect=RuntimeError("demo problem")):
            with self.assertRaisesRegex(RuntimeError, "demo problem"):
                integration.run_temporary_demo(self.folder, MONDAY)
        self.assertEqual(sorted(self.folder.iterdir()), before)

    # use_database() must put the old setting back, even after an error. 1 / 0 makes an error on purpose.
    def test_use_database_restores_the_setting(self):
        for previous in ({}, {db.DB_PATH_ENV: "before.db"}):
            with self.subTest(previous=previous), mock.patch.dict(os.environ):
                os.environ.pop(db.DB_PATH_ENV, None)
                os.environ.update(previous)
                with self.assertRaises(ZeroDivisionError), integration.use_database("other.db"):
                    self.assertEqual(os.environ[db.DB_PATH_ENV], "other.db")
                    1 / 0
                self.assertEqual(os.environ.get(db.DB_PATH_ENV), previous.get(db.DB_PATH_ENV))


# This lets us run the file directly.
if __name__ == "__main__":
    unittest.main()
