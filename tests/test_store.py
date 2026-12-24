"""People, settings, the unfinished workout, body weight and deleting. No Kivy window."""

import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from repquest import db, features, store
from team.kelvin import social
from team.mehmet_arif import integration, schema

DAY = "2026-12-23"
SETS = [{"exercise_id": "bench_press", "weight_kg": 40.0, "reps": 8}]


class StoreCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "school.db"
        data = features.open_data(self.path)
        data.__enter__()
        self.addCleanup(data.__exit__, None, None, None)

    def rows(self):
        with closing(db.connect()) as conn:
            return {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in db.table_names(conn)}


class PeopleTest(StoreCase):
    def test_test_profiles_are_not_people(self):
        self.assertEqual(store.people(), [])
        self.assertIsNone(store.active_person(self.path))

    def test_new_person_is_active(self):
        first, second = store.create_person("  Alex   Smith "), store.create_person("Sam")
        self.assertEqual([p["display_name"] for p in store.people()], ["Alex Smith", "Sam"])
        self.assertEqual(store.active_person(self.path)["user_id"], second)
        store.set_active_person(first)
        self.assertEqual(store.active_person(self.path)["display_name"], "Alex Smith")

    def test_names_are_checked(self):
        store.create_person("Alex")
        for name in ("", "   ", "a" * (store.MAX_NAME_LENGTH + 1), "alex"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                store.create_person(name)
        self.assertEqual(len(store.people()), 1)

    def test_rename(self):
        user_id = store.create_person("Alex")
        store.create_person("Sam")
        store.rename_person(user_id, "ALEX")
        self.assertEqual(store.people()[0]["display_name"], "ALEX")
        with self.assertRaises(ValueError):
            store.rename_person(user_id, "Sam")

    def test_active_person_only_reads(self):
        with tempfile.TemporaryDirectory() as folder:
            path = db.init_db(Path(folder) / "new.db")
            self.assertIsNone(store.active_person(path))
            with closing(db.connect(path)) as conn:
                self.assertEqual(db.table_names(conn), ["schema_meta"])

    def test_deleting_a_person_leaves_nothing_of_them_and_all_of_the_others(self):
        other = store.create_person("Sam")
        features.finish_workout(other, SETS, DAY, DAY)
        store.save_body_weight(other, DAY, 70)
        before = self.rows()
        user_id = store.create_person("Alex")
        integration.save_level_and_plan(
            user_id, "beginner", [{"day_number": 1, "position": 1, "exercise_id": "squat", "set_count": 2}], DAY)
        features.finish_workout(user_id, SETS, DAY, DAY)
        store.save_settings(user_id, weekly_goal=5)
        store.save_draft(user_id, {"day": DAY})
        store.save_body_weight(user_id, DAY, 80)
        social.send_friend_request(user_id, other)
        store.delete_person(user_id)
        self.assertEqual(self.rows(), before)
        self.assertEqual(store.active_person(self.path)["user_id"], other)


class SettingsTest(StoreCase):
    def test_settings_start_with_defaults_and_keep_changes(self):
        user_id = store.create_person("Alex")
        self.assertEqual(store.settings(user_id), store.DEFAULT_SETTINGS)
        store.save_settings(user_id, weekly_goal=5)
        store.save_settings(user_id, skin="dark")
        self.assertEqual(store.settings(user_id), {**store.DEFAULT_SETTINGS, "weekly_goal": 5, "skin": "dark"})
        with self.assertRaises(ValueError):
            store.save_settings(user_id, wrong=1)

    def test_draft_is_kept_for_each_person(self):
        first, second = store.create_person("Alex"), store.create_person("Sam")
        store.save_draft(first, {"day": DAY, "exercises": []})
        self.assertEqual(store.load_draft(first), {"day": DAY, "exercises": []})
        self.assertIsNone(store.load_draft(second))
        store.save_draft(first, None)
        self.assertIsNone(store.load_draft(first))


class WorkoutsAndWeightTest(StoreCase):
    def test_deleted_workout_takes_its_sets_and_xp_with_it(self):
        user_id, other = store.create_person("Alex"), store.create_person("Sam")
        before = self.rows()
        workout_id = features.finish_workout(user_id, SETS, DAY, DAY).workout_id
        with self.assertRaises(ValueError):
            store.delete_workout(other, workout_id)
        store.delete_workout(user_id, workout_id)
        self.assertEqual({**self.rows(), "app_state": 0}, {**before, "app_state": 0})

    def test_body_weight_keeps_one_value_a_day(self):
        user_id = store.create_person("Alex")
        store.save_body_weight(user_id, "2026-12-24", 81)
        store.save_body_weight(user_id, DAY, 80)
        store.save_body_weight(user_id, DAY, 80.5)
        self.assertEqual(store.body_weights(user_id), [(DAY, 80.5), ("2026-12-24", 81.0)])
        for bad in (0, 19.9, 401, float("nan")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                store.save_body_weight(user_id, DAY, bad)

    def test_the_team_tables_do_not_change(self):
        with closing(db.connect()) as conn:
            self.assertEqual(set(db.table_names(conn)), {*schema.TABLES, "schema_meta", *store.TABLES})


if __name__ == "__main__":
    unittest.main()
