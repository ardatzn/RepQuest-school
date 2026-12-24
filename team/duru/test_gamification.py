"""Acceptance and detail tests: XP, Game Levels, and Avatar. Owner: Duru Göktaş."""

import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from repquest import db
from team.arda.plan_generator import saved_level
from team.duru import gamification
from team.judith.workout_logger import finish_workout
from team.mehmet_arif import integration

DENIZ, ECE = "demo_deniz", "demo_ece"
DAY = "2026-12-22"


class GamificationTestCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        database = integration.use_database(Path(tmp.name) / "school.db")
        database.__enter__()
        self.addCleanup(database.__exit__, None, None, None)
        integration.prepare_database()

    def workout(self, user_id=DENIZ, day=DAY, sets=None):
        return finish_workout(user_id, "workout_a", sets or integration.demo_sets(), day)


class GamificationAcceptance(GamificationTestCase):
    def test_same_workout_never_gives_xp_twice(self):
        """Awarding XP twice for the same workout_id leaves total XP unchanged."""
        workout_id = self.workout()
        self.assertEqual(gamification.award_workout_xp(DENIZ, workout_id), 90)
        self.assertEqual(gamification.total_xp(DENIZ), 90)
        self.assertEqual(gamification.award_workout_xp(DENIZ, workout_id), 0)
        self.assertEqual(gamification.total_xp(DENIZ), 90)

    def test_level_up_does_not_change_fitness_level(self):
        """Passing an XP threshold raises the game level and avatar stage, not the fitness level."""
        integration.save_level_and_plan(DENIZ, "beginner", [], DAY)
        self.assertEqual(self.level_and_stage(), (1, "Rookie"))
        for _ in range(3):  # 270 XP
            gamification.award_workout_xp(DENIZ, self.workout())
        self.assertEqual(self.level_and_stage(), (3, "Athlete"))
        self.assertEqual(saved_level(DENIZ), "beginner")

    def level_and_stage(self):
        level = gamification.game_level(gamification.total_xp(DENIZ))
        return level, gamification.avatar_stage(level)


class XpTest(GamificationTestCase):
    def test_xp_follows_the_number_of_sets_and_the_training_day(self):
        one_set = [{"exercise_id": "squat", "weight_kg": 0, "reps": 5}]
        first, second = self.workout(day="2026-12-20", sets=one_set), self.workout(day=DAY)
        for workout_id in (second, first):
            gamification.award_workout_xp(DENIZ, workout_id)
        with closing(db.connect()) as conn:
            saved = {row["workout_id"]: (row["xp"], row["earned_date"]) for row in conn.execute("SELECT * FROM xp_awards")}
        self.assertEqual(saved, {first: (10, "2026-12-20"), second: (90, DAY)})

    def test_profiles_have_their_own_xp(self):
        workout_id = self.workout(ECE)
        with self.assertRaises(ValueError):
            gamification.award_workout_xp(DENIZ, workout_id)
        with self.assertRaises(ValueError):
            gamification.award_workout_xp(DENIZ, "unknown")
        gamification.award_workout_xp(ECE, workout_id)
        self.assertEqual((gamification.total_xp(DENIZ), gamification.total_xp(ECE)), (0, 90))


class LevelTest(unittest.TestCase):
    def test_every_level_needs_50_xp_more(self):
        for xp, progress in ((0, (1, 0, 100)), (99, (1, 99, 100)), (100, (2, 0, 150)), (249, (2, 149, 150)),
                             (250, (3, 0, 200)), (450, (4, 0, 250))):
            with self.subTest(xp=xp):
                self.assertEqual(gamification.level_progress(xp), progress)
                self.assertEqual(gamification.game_level(xp), progress[0])
        with self.assertRaises(ValueError):
            gamification.game_level(-1)

    def test_stage_changes_at_exactly_its_first_level(self):
        for level, stage in ((1, "Rookie"), (2, "Rookie"), (3, "Athlete"), (5, "Athlete"), (6, "Contender"),
                             (9, "Contender"), (10, "Champion"), (15, "Master"), (19, "Master"), (20, "Legend"),
                             (50, "Legend")):
            with self.subTest(level=level):
                self.assertEqual(gamification.avatar_stage(level), stage)
        with self.assertRaises(ValueError):
            gamification.avatar_stage(0)

    def test_next_stage(self):
        self.assertEqual(gamification.next_stage(1).name, "Athlete")
        self.assertEqual(gamification.next_stage(3).name, "Contender")
        self.assertIsNone(gamification.next_stage(20))


def workout(day, *sets):
    return {"workout_id": day, "training_date": day,
            "sets": [{"exercise_id": name, "weight_kg": weight, "reps": reps} for name, weight, reps in sets]}


class MuscleTest(unittest.TestCase):
    def test_a_set_trains_the_main_muscle_and_the_helping_ones(self):
        xp = gamification.muscle_xp([workout(DAY, ("bench_press", 40, 8), ("bench_press", 40, 8), ("squat", 60, 5))])
        self.assertEqual(xp, {"chest": 20, "back": 0, "legs": 10, "shoulders": 10, "arms": 10, "core": 5})

    def test_growth_runs_from_0_to_1(self):
        sizes = [gamification.growth(xp) for xp in (0, 40, 1000, 4000, 9000)]
        self.assertEqual(sizes, sorted(sizes))
        self.assertEqual((sizes[0], sizes[2], sizes[-1]), (0, 0.5, 1))


class AchievementTest(unittest.TestCase):
    def test_nothing_is_earned_without_a_workout(self):
        self.assertEqual(gamification.earned([]), set())
        self.assertEqual([value for _, value in gamification.achievements([])], [0] * len(gamification.ACHIEVEMENTS))

    def test_achievements_are_earned_at_exactly_their_target(self):
        history = [workout(f"2026-12-{day:02d}", ("squat", 100, 5)) for day in (23, 22, 21)]
        self.assertEqual(gamification.earned(history), {"first_workout", "streak_3", "weight_100"})
        self.assertEqual(gamification.earned(history[:2]), {"first_workout", "weight_100"})

    def test_all_muscles_must_be_trained_in_the_same_week(self):
        ids = ["bench_press", "dumbbell_row", "squat", "overhead_press", "biceps_curl"]
        week = workout("2026-12-22", *[(name, 10, 5) for name in ids])
        self.assertNotIn("all_muscles", gamification.earned([week, workout("2026-12-20", ("cable_crunch", 10, 5))]))
        self.assertIn("all_muscles", gamification.earned([week, workout("2026-12-21", ("cable_crunch", 10, 5))]))

    def test_keys_are_unique(self):
        keys = [item.key for item in gamification.ACHIEVEMENTS]
        self.assertEqual(len(set(keys)), len(keys))


if __name__ == "__main__":
    unittest.main()
