"""The numbers behind the charts, records and calendar, and what a finished workout changes. No Kivy window."""

import unittest
from datetime import date

from repquest import features, stats, store
from team.duru import gamification
from tests.test_store import StoreCase


def workout(day, *sets):
    return {"workout_id": day, "training_date": day,
            "sets": [{"exercise_id": name, "weight_kg": weight, "reps": reps} for name, weight, reps in sets]}


HISTORY = [  # The newest first, like workout_history.
    workout("2026-12-23", ("bench_press", 45, 6), ("bench_press", 40, 10), ("push_up", 0, 20)),
    workout("2026-12-21", ("bench_press", 42.5, 8), ("squat", 60, 8)),
    workout("2026-12-10", ("bench_press", 40, 8), ("push_up", 0, 15)),
]


class TextTest(unittest.TestCase):
    def test_days(self):
        for day, text in (("2026-12-24", "Today"), ("2026-12-23", "Yesterday"), ("2026-12-21", "Mon 21 Dec"),
                          ("2025-12-24", "Wed 24 Dec 2025")):
            self.assertEqual(stats.day_name(day, "2026-12-24"), text)

    def test_sets_and_volume(self):
        texts = [stats.set_text(item) for item in workout("x", ("squat", 62.5, 8), ("push_up", 0, 1), ("push_up", 0, 9))["sets"]]
        self.assertEqual(texts, ["62.5 kg × 8", "1 rep", "9 reps"])
        self.assertEqual([stats.volume_text(kg) for kg in (0, 9999, 12_345)], ["0 kg", "9,999 kg", "12.3 t"])
        self.assertEqual(stats.volume(HISTORY[1]["sets"]), 42.5 * 8 + 480)

    def test_title_from_the_muscles(self):
        for ids, text in ((["bench_press"], "Chest"), (["bench_press", "squat"], "Chest & Legs"),
                          (["squat", "leg_press", "bench_press"], "Legs & Chest"), ([], "Workout"),
                          (["bench_press", "squat", "dumbbell_row", "overhead_press", "biceps_curl"], "Full body")):
            self.assertEqual(stats.muscle_title(ids), text)


class RecordsTest(unittest.TestCase):
    def test_best_set_is_the_heaviest_and_then_the_one_with_more_reps(self):
        best = stats.best_sets(HISTORY)
        self.assertEqual((best["bench_press"]["weight_kg"], best["bench_press"]["training_date"]), (45, "2026-12-23"))
        self.assertEqual(best["push_up"]["reps"], 20)

    def test_first_time_is_not_a_record(self):
        self.assertEqual([item["exercise_id"] for item in stats.new_records(HISTORY[1:], HISTORY[0]["sets"])],
                         ["bench_press", "push_up"])
        self.assertEqual(stats.new_records([], HISTORY[0]["sets"]), [])
        self.assertEqual(stats.new_records(HISTORY, HISTORY[0]["sets"]), [])
        self.assertEqual(stats.record_count(HISTORY), 3)

    def test_sessions_are_per_day_and_oldest_first(self):
        sessions = stats.exercise_sessions([workout("2026-12-23", ("squat", 70, 5)), *HISTORY], "squat")
        self.assertEqual([(s.day, s.best["weight_kg"]) for s in sessions], [("2026-12-21", 60), ("2026-12-23", 70)])
        self.assertEqual(stats.last_sets(HISTORY, "squat"), HISTORY[1]["sets"][1:])
        self.assertEqual(stats.last_sets(HISTORY, "pull_up"), [])

    def test_trained_exercises_start_with_the_most_frequent(self):
        self.assertEqual([e.exercise_id for e in stats.trained_exercises(HISTORY)], ["bench_press", "push_up", "squat"])


class WeeksTest(unittest.TestCase):
    def test_weeks_run_from_monday_to_sunday_and_show_empty_weeks(self):
        weeks = stats.weeks(HISTORY, "2026-12-24", 3)
        self.assertEqual([week.monday for week in weeks], [date(2026, 12, 7), date(2026, 12, 14), date(2026, 12, 21)])
        self.assertEqual([(week.workouts, week.sets) for week in weeks], [(1, 2), (0, 0), (2, 5)])
        self.assertEqual(weeks[0].volume, 320)

    def test_best_streak(self):
        days = ["2026-12-24", "2026-12-20", "2026-12-19", "2026-12-18", "2026-12-18", "2026-12-01"]
        self.assertEqual(stats.best_streak([workout(day, ("squat", 1, 1)) for day in days]), 3)
        self.assertEqual(stats.best_streak([]), 0)

    def test_muscle_sets_count_the_main_muscle_from_a_day_on(self):
        self.assertEqual(stats.muscle_sets(HISTORY)["chest"], 6)
        since = stats.muscle_sets(HISTORY, "2026-12-21")
        self.assertEqual((since["chest"], since["legs"], since["arms"]), (4, 1, 0))


class FinishWorkoutTest(StoreCase):
    def setUp(self):
        super().setUp()
        self.user_id = store.create_person("Alex")

    def finish(self, day, *sets, **options):
        return features.finish_workout(self.user_id, workout(day, *sets)["sets"], day, "2026-12-24", **options)

    def test_result_shows_xp_level_records_and_awards(self):
        first = self.finish("2026-12-21", *[("bench_press", 40.0, 8)] * 9)
        self.assertEqual((first.xp, first.level_up, first.records), (90, False, []))
        self.assertEqual([item.key for item in first.achievements], ["first_workout"])
        second = self.finish("2026-12-22", ("bench_press", 42.5, 8), ("squat", 60.0, 5))
        self.assertEqual((second.xp, second.level_up, second.after.level, second.after.xp_into_level), (20, True, 2, 10))
        self.assertEqual([item["weight_kg"] for item in second.records], [42.5])
        self.assertEqual(second.after.streak, 0)  # Nothing yesterday or today.
        self.assertGreater(second.after.growth["chest"], second.after.growth["legs"])

    def test_edited_workout_replaces_the_old_one(self):
        old = self.finish("2026-12-23", ("bench_press", 40.0, 8), ("bench_press", 40.0, 8))
        new = self.finish("2026-12-23", ("bench_press", 40.0, 9), replaces=old.workout_id)
        self.assertEqual([item["workout_id"] for item in new.after.history], [new.workout_id])
        self.assertEqual((new.after.xp, new.records), (10, []))

    def test_next_plan_day_goes_round(self):
        plan = [{"day_number": day, "position": 1, "exercise_id": "squat", "set_count": 1} for day in (1, 2)]
        from team.mehmet_arif import integration

        integration.save_level_and_plan(self.user_id, "beginner", plan, "2026-12-23")
        self.assertEqual(features.read_summary(self.user_id, "2026-12-24").next_plan_day(), 1)
        for done, following in ((1, 2), (2, 1)):
            result = self.finish("2026-12-23", ("squat", 50.0, 5), plan_day=done)
            self.assertEqual(result.after.next_plan_day(), following)

    def test_draft_is_gone_after_finishing(self):
        store.save_draft(self.user_id, {"day": "2026-12-23"})
        self.finish("2026-12-23", ("squat", 50.0, 5))
        self.assertIsNone(store.load_draft(self.user_id))

    def test_new_person_starts_at_level_one(self):
        summary = features.read_summary(self.user_id, "2026-12-24")
        self.assertEqual((summary.level, summary.xp, summary.stage), (1, 0, gamification.AVATAR_STAGES[0]))
        self.assertIsNone(summary.next_plan_day())


if __name__ == "__main__":
    unittest.main()
