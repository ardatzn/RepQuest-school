"""Acceptance and detail tests: XP, Game Levels, and Avatar. Owner: Duru Göktaş."""

import tempfile
import unittest
from pathlib import Path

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
        self.assertEqual(gamification.xp_history(DENIZ), [
            {"workout_id": second, "xp": 90, "earned_date": DAY},
            {"workout_id": first, "xp": 10, "earned_date": "2026-12-20"},
        ])

    def test_profiles_have_their_own_xp(self):
        workout_id = self.workout(ECE)
        with self.assertRaises(ValueError):
            gamification.award_workout_xp(DENIZ, workout_id)
        with self.assertRaises(ValueError):
            gamification.award_workout_xp(DENIZ, "unknown")
        gamification.award_workout_xp(ECE, workout_id)
        self.assertEqual((gamification.total_xp(DENIZ), gamification.total_xp(ECE)), (0, 90))
        self.assertEqual(gamification.xp_history(DENIZ), [])


class LevelTest(unittest.TestCase):
    def test_level_changes_at_exactly_every_100_xp(self):
        for xp, level, into in ((0, 1, 0), (99, 1, 99), (100, 2, 0), (199, 2, 99), (900, 10, 0)):
            with self.subTest(xp=xp):
                self.assertEqual((gamification.game_level(xp), gamification.xp_into_level(xp)), (level, into))
        with self.assertRaises(ValueError):
            gamification.game_level(-1)

    def test_stage_changes_at_exactly_its_first_level(self):
        for level, stage in ((1, "Rookie"), (2, "Rookie"), (3, "Athlete"), (5, "Athlete"), (6, "Champion"),
                             (9, "Champion"), (10, "Legend"), (50, "Legend")):
            with self.subTest(level=level):
                self.assertEqual(gamification.avatar_stage(level), stage)
        with self.assertRaises(ValueError):
            gamification.avatar_stage(0)

    def test_every_stage_looks_different_and_fits_the_pixel_art(self):
        looks = {(tuple(sorted(stage.colors.items())), tuple(sorted(stage.rows.items())))
                 for stage in gamification.AVATAR_STAGES}
        self.assertEqual(len(looks), len(gamification.AVATAR_STAGES))
        for stage in gamification.AVATAR_STAGES:
            for index, row in stage.rows.items():
                self.assertTrue(0 <= index < 16 and len(row) == 12, stage.name)
                self.assertLessEqual(set(row) - {"."}, set(stage.colors), stage.name)


if __name__ == "__main__":
    unittest.main()
