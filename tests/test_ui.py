"""The screens on small phones and with large text, the shared widgets and the charts."""

import unittest
from datetime import date, timedelta

from repquest.team_registry import ASSIGNMENTS
from tests.app_case import AppCase, HAS_DISPLAY, settle

if HAS_DISPLAY:
    from kivy.metrics import dp

    from repquest import routes, theme
    from repquest.ui import charts, forms, widgets
    from repquest.ui.avatar import CharacterView

EXERCISES = ("bench_press", "overhead_triceps_extension", "squat", "push_up", "incline_dumbbell_press")


class SmallPhoneTest(AppCase):
    """Every screen at 320 dp, with the normal and with the largest font size of Android."""

    def fill(self):
        self.join("Alexandra Montgomery")
        for days in (40, 9, 3, 1, 0):
            day = (date(2026, 12, 24) - timedelta(days=days)).isoformat()
            self.log_workout(*[(name, 102.5 - days, 12) for name in EXERCISES for _ in range(3)], day=day)
        plan = self.screen(routes.PLAN)
        self.open("training", routes.PLAN)
        plan.create_plan()

    def check_screens(self, scale):
        self.at_scale(scale)
        # New widgets are made with the new font size.
        app = self.app = self.start_app()
        self.fill()
        workout = app.summary().history[0]["workout_id"]
        log = self.screen(routes.LOG)
        log.begin(self.TODAY, plan_day=1)
        for tab, *route in (
            ("home",), ("training",), ("progress",), ("hero",), ("home", routes.SETTINGS), ("training", routes.PLAN),
            ("training", routes.LIBRARY), ("training", routes.EXERCISE, "bench_press"), ("training", routes.PLAN_DAY, 1),
            ("progress", routes.HISTORY), ("progress", routes.WORKOUT, workout), ("progress", routes.LEADERBOARD),
            ("hero", routes.AWARDS), ("home", routes.LOG),
        ):
            with self.subTest(scale=scale, screen=(tab, *route)):
                screen = self.open(tab, *route)
                app.manager.remove_widget(screen)
                screen.size_hint = (None, None)
                screen.size = (dp(320), dp(568))
                settle(screen)
                self.assert_fits(screen)
                for item in screen.walk(restrict=True):
                    if isinstance(item, widgets.QuestButton):
                        self.assertLessEqual(item.width, dp(320) - dp(20))
                app.manager.add_widget(screen)

    def test_normal_text(self):
        self.check_screens(1.0)

    def test_largest_text(self):
        self.check_screens(2.0)


class CleanAppTest(AppCase):
    def test_no_screen_shows_the_assignments_or_test_profiles(self):
        """The app is for training. Team texts are only on the database screen."""
        self.join()
        names = [part for item in ASSIGNMENTS for part in item.student.split()]
        for tab, *route in (("home",), ("training",), ("progress",), ("hero",), ("home", routes.SETTINGS),
                            ("training", routes.PLAN), ("training", routes.LIBRARY), ("progress", routes.HISTORY),
                            ("progress", routes.LEADERBOARD), ("hero", routes.AWARDS), ("home", routes.LOG)):
            text = self.text(self.open(tab, *route))
            with self.subTest(screen=(tab, *route)):
                for word in ("ASSIGN", "Assigned", "demo", "Demo", "ACCEPTANCE", "team/", *names):
                    self.assertNotIn(word, text)


class WidgetsTest(AppCase):
    def test_field_text_has_its_own_color(self):
        """The color of the surface must not become the color of the text."""
        field = forms.FormField("Name")
        self.assertEqual(tuple(field._text_color.rgba), tuple(theme.TEXT_SECONDARY))
        field.text = "Alex"
        self.assertEqual(tuple(field._text_color.rgba), tuple(theme.TEXT_PRIMARY))

    def test_a_long_word_gets_smaller_instead_of_breaking(self):
        self.at_scale(2.0)
        text = widgets.title("Champion", width=dp(70))
        settle(text)
        one_line = text.font_size * 1.6
        self.assertLess(text.height, one_line)
        text.width = dp(300)
        settle(text)
        self.assertAlmostEqual(text.font_size, theme.font_px(theme.TITLE.size), delta=0.2)

    def test_stepper_stays_inside_its_limits(self):
        seen = []
        stepper = forms.Stepper(3, 1, 4, unit="days", on_change=seen.append)
        for _ in range(3):
            self.tap(stepper.plus)
        self.assertEqual((stepper.value, stepper.answer.text), (4, "4 days"))
        for _ in range(5):
            self.tap(stepper.minus)
        self.assertEqual((stepper.value, stepper.answer.text), (1, "1 day"))
        self.assertEqual(seen, [4, 4, 4, 3, 2, 1, 1, 1])

    def test_button_with_an_icon_keeps_both_in_the_middle(self):
        button = widgets.QuestButton("Start", icon="play", width=dp(300))
        settle(button)
        middle = (button.icon.x + button.label.x + button.label.width) / 2
        self.assertAlmostEqual(middle, button.x + button.width / 2, delta=dp(4))

    def test_every_icon_is_in_the_icon_font(self):
        from kivy.core.text import Label as CoreLabel

        def pixels(character):
            made = CoreLabel(text=character, font_name=theme.FONT_ICONS, font_size=40)
            made.refresh()
            return made.texture.size, made.texture.pixels

        widgets.ensure_fonts()
        missing = pixels("\ue000\uefff"[1])
        found = {name: pixels(chr(code)) for name, code in widgets.ICONS.items()}
        for name, picture in found.items():
            with self.subTest(icon=name):
                self.assertNotEqual(picture, missing)
        self.assertEqual(len({picture for _, picture in found.values()}), len(found))

    def test_character_has_whole_pixels(self):
        self.join()
        view = CharacterView(size=(dp(200), dp(200)))
        view.show(self.app.summary())
        width, height = view._picture.size
        self.assertEqual((width % 64, height % 76), (0, 0))
        self.assertEqual(view._frames[0].size, (64, 76))


class ChartsTest(AppCase):
    def test_axis_values_are_round_and_cover_the_data(self):
        for low, high in ((0, 4), (0, 13_720), (38.5, 62.5), (79, 82.4), (0, 1), (99.9, 100.1)):
            ticks = charts.nice_ticks(low, high)
            with self.subTest(low=low, high=high):
                self.assertLessEqual(ticks[0], low + 1e-9)
                self.assertGreaterEqual(ticks[-1], high - 1e-6)
                self.assertTrue(3 <= len(ticks) <= 6, ticks)

    def test_axis_labels_are_short(self):
        self.assertEqual([charts.short_number(value) for value in (0, 950, 2500, 12_000, 62.5)],
                         ["0", "950", "2.5k", "12k", "62.5"])

    def test_tap_selects_the_nearest_mark_and_a_second_tap_clears_it(self):
        class Touch:
            def __init__(self, x, y):
                self.x, self.y, self.pos = x, y, (x, y)
                self.ud, self.grab_current, self.is_mouse_scrolling = {}, None, False

        chart = charts.LineChart([("2026-12-01", 40), ("2026-12-11", 45), ("2026-12-21", 50)], size=(dp(300), dp(170)))
        settle(chart)
        places = chart._places()
        self.assertAlmostEqual(places[1][0] - places[0][0], places[2][0] - places[1][0])  # Placed by date.
        for expected in (1, None):
            touch = Touch(places[1][0] + 5, chart.y + 60)
            chart.on_touch_down(touch)
            chart.on_touch_up(touch)
            self.assertEqual(chart.selected, expected)
        chart.on_touch_down(Touch(places[1][0], chart.y + 20))  # A scroll is not a tap.
        chart.on_touch_up(Touch(places[1][0], chart.y + 120))
        self.assertIsNone(chart.selected)

    def test_chart_uses_the_full_width(self):
        chart = charts.LineChart([("2026-12-01", 40), ("2026-12-11", 45)])
        box = widgets.column(chart, width=dp(360))
        settle(box)
        self.assertEqual(chart.right_edge, chart.x + dp(360) - dp(6))

    def test_empty_charts_draw(self):
        for chart in (charts.BarChart(), charts.LineChart(), charts.LineChart([("2026-12-01", 0)])):
            chart.width = dp(300)
            settle(chart)


if __name__ == "__main__":
    unittest.main()
