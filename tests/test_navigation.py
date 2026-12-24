"""Tab back stacks and routes. These rules need no Kivy window."""

import unittest

from repquest import routes
from repquest.navigation import TABS, TabStacks
from repquest.team_registry import ASSIGNMENTS


class TabStacksTest(unittest.TestCase):
    def test_four_tabs(self):
        self.assertEqual([tab.label for tab in TABS], ["Today", "Training", "Progress", "Character"])

    def test_starts_on_today(self):
        nav = TabStacks()
        self.assertEqual((nav.current_tab, nav.top), ("home", "home"))

    def test_back_returns_to_the_screen_that_opened_this_one(self):
        nav = TabStacks()
        nav.select_tab("progress")
        nav.push(routes.HISTORY)
        nav.push("workout:1")
        self.assertTrue(nav.back())
        self.assertEqual(nav.top, routes.HISTORY)
        self.assertTrue(nav.back())
        self.assertEqual((nav.current_tab, nav.top), ("progress", "progress"))

    def test_back_on_a_tab_root_shows_today_and_back_on_today_is_not_handled(self):
        nav = TabStacks()
        nav.select_tab("hero")
        self.assertTrue(nav.back())
        self.assertEqual(nav.top, "home")
        self.assertFalse(nav.back())

    def test_each_tab_keeps_its_own_stack(self):
        nav = TabStacks()
        nav.select_tab("training")
        nav.push(routes.LIBRARY)
        nav.select_tab("progress")
        self.assertEqual(nav.top, "progress")
        nav.select_tab("training")
        self.assertEqual(nav.top, routes.LIBRARY)

    def test_tapping_the_shown_tab_returns_it_to_its_root(self):
        nav = TabStacks()
        nav.select_tab("training")
        nav.push(routes.LIBRARY)
        self.assertTrue(nav.select_tab("training"))
        self.assertEqual(nav.stack_of("training"), ("training",))
        self.assertFalse(nav.select_tab("training"))


class RoutesTest(unittest.TestCase):
    def test_a_route_can_carry_an_argument(self):
        self.assertEqual(routes.route(routes.EXERCISE, "squat"), "exercise:squat")
        self.assertEqual(routes.route(routes.PLAN_DAY, 2), "plan_day:2")
        self.assertEqual(routes.split("exercise:squat"), ("exercise", "squat"))
        self.assertEqual(routes.split(routes.HISTORY), ("history", ""))

    def test_every_team_screen_can_be_reached(self):
        self.assertEqual(set(routes.WAYS), {item.screen_name for item in ASSIGNMENTS})
        for screen, ways in routes.WAYS.items():
            with self.subTest(screen=screen):
                self.assertTrue(ways)


if __name__ == "__main__":
    unittest.main()
