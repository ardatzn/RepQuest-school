"""Acceptance and detail tests: Friends and Weekly Leaderboard. Owner: Kelvin Chukwukelu."""

import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from repquest import db
from team.kelvin import social
from team.mehmet_arif import integration

DENIZ, ECE = "demo_deniz", "demo_ece"
LAST_SUNDAY, MONDAY, SUNDAY, NEXT_MONDAY = "2026-12-20", "2026-12-21", "2026-12-27", "2026-12-28"


class SocialTestCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        database = integration.use_database(Path(tmp.name) / "school.db")
        database.__enter__()
        self.addCleanup(database.__exit__, None, None, None)
        integration.prepare_database()

    def become_friends(self):
        social.send_friend_request(DENIZ, ECE)
        social.accept_friend_request(ECE, DENIZ)

    def train(self, user_id, *days):
        for day in days:  # 90 XP each.
            integration.complete_workout(user_id, "workout_a", integration.demo_sets(), day)

    def board(self, user_id, week_start=MONDAY):
        return [(row["rank"], row["user_id"], row["week_xp"]) for row in social.weekly_leaderboard(user_id, week_start)]


class SocialAcceptance(SocialTestCase):
    def test_demo_friends_see_each_other_on_leaderboard(self):
        """After Deniz and Ece become friends, both appear on each other's leaderboard."""
        self.assertEqual(self.board(DENIZ), [(1, DENIZ, 0)])
        self.become_friends()
        for user_id in (DENIZ, ECE):
            self.assertEqual({row[1] for row in self.board(user_id)}, {DENIZ, ECE})

    def test_previous_week_xp_does_not_count(self):
        """XP earned in the previous week does not change the selected week's ranking."""
        self.become_friends()
        self.train(ECE, MONDAY)
        before = self.board(DENIZ)
        self.train(DENIZ, LAST_SUNDAY, LAST_SUNDAY)
        self.assertEqual(self.board(DENIZ), before)
        self.assertEqual(before, [(1, ECE, 90), (2, DENIZ, 0)])
        self.assertEqual(self.board(DENIZ, social.move_week(MONDAY, -1)), [(1, DENIZ, 180), (2, ECE, 0)])


class FriendRequestTest(SocialTestCase):
    def states(self):
        return social.friendship_status(DENIZ, ECE), social.friendship_status(ECE, DENIZ)

    def test_states_of_a_request(self):
        self.assertEqual(self.states(), ("none", "none"))
        social.send_friend_request(DENIZ, ECE)
        self.assertEqual(self.states(), ("sent", "received"))
        social.accept_friend_request(ECE, DENIZ)
        self.assertEqual(self.states(), ("friends", "friends"))

    def test_sender_cannot_accept_and_pending_friends_are_not_ranked(self):
        social.send_friend_request(DENIZ, ECE)
        with self.assertRaises(ValueError):
            social.accept_friend_request(DENIZ, ECE)
        self.assertEqual(self.states(), ("sent", "received"))
        self.assertEqual(self.board(DENIZ), [(1, DENIZ, 0)])

    def test_impossible_requests_are_rejected(self):
        with self.assertRaises(ValueError):
            social.send_friend_request(DENIZ, DENIZ)
        with self.assertRaises(ValueError):
            social.accept_friend_request(ECE, DENIZ)
        social.send_friend_request(DENIZ, ECE)
        for sender, other in ((DENIZ, ECE), (ECE, DENIZ)):
            with self.assertRaises(ValueError):
                social.send_friend_request(sender, other)


class WeekTest(SocialTestCase):
    def test_weeks_start_on_monday(self):
        self.assertEqual([social.week_of(day) for day in (LAST_SUNDAY, MONDAY, SUNDAY, NEXT_MONDAY)],
                         ["2026-12-14", MONDAY, MONDAY, NEXT_MONDAY])
        self.assertEqual(social.move_week(MONDAY, 2), "2027-01-04")
        with self.assertRaises(ValueError):
            social.weekly_leaderboard(DENIZ, SUNDAY)

    def test_monday_and_sunday_count_and_the_next_monday_does_not(self):
        self.train(DENIZ, MONDAY, SUNDAY, NEXT_MONDAY)
        self.assertEqual(self.board(DENIZ), [(1, DENIZ, 180)])

    def test_equal_xp_gives_an_equal_rank(self):
        self.become_friends()
        with closing(db.connect()) as conn, conn:
            conn.execute("INSERT INTO profiles (user_id, display_name) VALUES ('demo_third', 'Third (demo)')")
        social.send_friend_request("demo_third", DENIZ)
        social.accept_friend_request(DENIZ, "demo_third")
        self.train(DENIZ, MONDAY)
        self.train(ECE, MONDAY)
        self.assertEqual(self.board(DENIZ), [(1, DENIZ, 90), (1, ECE, 90), (3, "demo_third", 0)])
        self.assertEqual({row[1] for row in self.board(ECE)}, {DENIZ, ECE})  # Third is not a friend of Ece.


if __name__ == "__main__":
    unittest.main()
