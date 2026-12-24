"""Uses the whole app by tapping, like a person: from the first start to the leaderboard."""

import unittest
from unittest import mock

from tests.app_case import AppCase, HAS_DISPLAY, settle

if HAS_DISPLAY:
    from kivy.core.window import Window
    from kivy.metrics import dp
    from kivy.uix.modalview import ModalView

    from repquest import routes, store
    from repquest.ui.result import ResultView
    from team.judith import screen as log_module


class FlowCase(AppCase):
    def log(self):
        return self.screen(routes.LOG)

    def pick(self, *exercise_ids):
        """Add exercises to the shown workout or plan day from the library."""
        self.tap(self.screen().add_button)
        library = self.screen(routes.LIBRARY)
        self.assertEqual(self.app.current_screen, routes.LIBRARY)
        for exercise_id in exercise_ids:
            self.tap(library.rows[exercise_id])
        self.tap(library.add_button)

    def enter(self, card, *values, done=True):
        """Type weight and reps into the sets of one exercise card."""
        for row, (weight, reps) in zip(card.rows, values):
            row.weight.text, row.reps.text = str(weight), str(reps)
            if done:
                self.tap(row.tick)

    def result(self):
        view = self.dialog()
        self.assertIsInstance(view, ResultView)
        return view


class FirstStartTest(FlowCase):
    def test_welcome_asks_for_a_name_and_opens_today(self):
        self.assertEqual(self.app.current_screen, routes.WELCOME)
        self.assertIsNone(self.app.bottom_bar.parent)
        welcome = self.screen()
        self.tap(welcome.start_button)
        self.assertEqual((self.app.current_screen, welcome.message.text), (routes.WELCOME, "Enter a name"))
        self.join("Alex", goal=4)
        self.assertEqual(self.app.current_screen, "home")
        self.assertIsNotNone(self.app.bottom_bar.parent)
        self.assertIn("Hi, Alex", self.texts())
        self.assertIn("0 of 4 days", self.texts())

    def test_person_is_still_there_after_a_new_start(self):
        user_id = self.join("Alex")
        self.app = self.start_app()
        self.assertEqual((self.app.active_user_id, self.app.current_screen), (user_id, "home"))

    def test_markup_in_a_name_is_shown_as_text(self):
        self.join("[b]Al[/b]")
        self.assertIn("Hi, &bl;b&br;Al&bl;/b&br;", self.texts())


class WorkoutTest(FlowCase):
    def test_log_a_workout_and_earn_xp(self):
        self.join()
        self.tap(self.screen().start_button)
        self.assertEqual(self.app.current_screen, routes.LOG)
        self.pick("bench_press", "squat")
        self.assertEqual(self.app.current_screen, routes.LOG)
        bench, squat = self.log().cards
        self.enter(bench, (40, 10), (42.5, 8), (45, 6))
        self.assertTrue(self.log().rest.running)
        self.enter(squat, (60, 8), (60, 8), (60, 8))
        self.assertEqual(self.log().finish_button.text, "Finish workout · +60 XP")
        self.assertFalse(self.log().rest.running)  # Every set is done.
        self.tap(self.log().finish_button)
        self.assertIn("+60 XP", self.text(self.result()))
        self.assertIn("First step", self.text(self.result()))
        self.close_dialogs()
        self.assertEqual(self.app.current_screen, "home")
        text = self.text()
        for expected in ("60 / 100 XP to level 2", "Chest & Legs", "3 × Bench Press", "45 kg × 6", "+60 XP", "1 of 3 days"):
            self.assertIn(expected, text)
        workout = self.app.summary().history[0]
        self.assertEqual((workout["training_date"], workout["template_id"], len(workout["sets"])), (self.TODAY, None, 6))

    def test_level_up_and_new_record_are_shown(self):
        self.join()
        self.log_workout(*[("bench_press", 40, 10)] * 9, day="2026-12-22")
        self.log().begin(self.TODAY, exercise_id="bench_press")
        card = self.log().cards[0]
        self.assertEqual(len(card.rows), 9)  # As many sets as the last time, with its values.
        self.assertEqual((card.rows[0].weight.text, card.rows[0].reps.text), ("40", "10"))
        self.enter(card, (50, 5))
        self.tap(self.log().finish_button)
        self.answer("Save only the 1 ticked set")
        text = self.text(self.result())
        for expected in ("Level up!", "Level 2", "New records", "50 kg × 5", "0 / 150 XP to level 3"):
            self.assertIn(expected, text)

    def test_a_ticked_set_fills_the_next_one(self):
        self.join()
        self.log().begin(self.TODAY)
        self.tap(self.log().template_button)
        log = self.log()
        rows = log.cards[0].rows
        rows[0].weight.text, rows[0].reps.text = "42,5", "9"
        self.tap(rows[0].tick)
        self.assertEqual([(line.weight.text, line.reps.text) for line in rows], [("42,5", "9"), ("42,5", "9"), ("", "")])
        self.assertEqual(rows[1].item, {"weight": "42,5", "reps": "9", "done": False, "filled": True})
        self.assertEqual(rows[2].item, {"weight": "", "reps": "", "done": False})
        rows[1].reps.text = "8"
        self.assertEqual(rows[1].item, {"weight": "42,5", "reps": "8", "done": False})

    def test_nothing_can_be_saved_without_a_set(self):
        self.join()
        self.log().begin(self.TODAY, exercise_id="squat")
        self.tap(self.log().finish_button)
        self.assertEqual(self.log().message.text, log_module.NOTHING_DONE)
        self.tap(self.log().cards[0].rows[0].tick)
        self.assertEqual(self.log().message.text, log_module.WRONG_SET)
        self.assertEqual(self.app.summary().history, [])

    def test_open_sets_can_be_ticked_at_the_end(self):
        self.join()
        self.log().begin(self.TODAY, exercise_id="squat")
        self.enter(self.log().cards[0], (60, 8), (60, 8), done=False)
        self.tap(self.log().finish_button)
        self.answer("Tick and save all 2")
        self.assertEqual(len(self.app.summary().history[0]["sets"]), 2)

    def test_sets_and_exercises_can_be_added_and_removed(self):
        self.join()
        self.log().begin(self.TODAY, exercise_id="squat")
        card = self.log().cards[0]
        self.enter(card, (60, 8), (60, 8), (60, 8), done=False)
        self.tap(card.add_button)
        self.assertEqual([(row.weight.text, row.reps.text) for row in card.rows], [("60", "8")] * 4)
        self.tap(card.remove_set_button)
        self.assertEqual(len(card.rows), 3)
        self.pick("push_up")
        self.tap(self.log().cards[0].remove_button)
        self.assertEqual([item.item["exercise_id"] for item in self.log().cards], ["push_up"])

    def test_library_marks_what_is_already_in_the_workout(self):
        self.join()
        self.log().begin(self.TODAY, exercise_id="squat")
        self.tap(self.log().add_button)
        library = self.screen(routes.LIBRARY)
        self.tap(library.rows["squat"])
        self.assertEqual((library.chosen, library.rows["squat"].mark.name), ([], "check"))

    def test_unfinished_workout_survives_closing_the_app(self):
        self.join()
        self.log().begin(self.TODAY, exercise_id="squat")
        self.enter(self.log().cards[0], (60, 8))
        self.assertTrue(self.app.on_pause())
        self.app = self.start_app()
        self.assertIn("Workout in progress", self.texts())
        self.tap(self.screen().start_button)
        row = self.log().cards[0].rows[0]
        self.assertEqual((row.weight.text, row.reps.text, row.item["done"]), ("60", "8", True))

    def test_new_workout_asks_before_it_replaces_an_unfinished_one(self):
        self.join()
        self.log().begin(self.TODAY, exercise_id="squat")
        self.app.go_back()
        self.log().begin(self.TODAY, exercise_id="push_up")
        self.answer("Continue it")
        self.assertEqual(self.log().cards[0].item["exercise_id"], "squat")
        self.app.go_back()
        self.log().begin(self.TODAY, exercise_id="push_up")
        self.answer("Discard it and start new")
        self.assertEqual([card.item["exercise_id"] for card in self.log().cards], ["push_up"])

    def test_discard(self):
        self.join()
        self.log().begin(self.TODAY, exercise_id="squat")
        self.tap(self.log().discard_button)
        self.answer("Discard")
        self.assertEqual(self.app.current_screen, "home")
        self.assertIsNone(self.app.summary().draft)

    def test_past_day_can_be_logged_but_not_a_future_one(self):
        self.join()
        self.tap(self.screen().day_buttons[1])  # Tuesday
        self.assertEqual(self.screen().start_button.text, "Log workout for Tue 22 Dec")
        self.screen().day_buttons[4].dispatch("on_release")  # Friday is in the future.
        self.assertIn("Tue 22 Dec", self.texts())
        self.tap(self.screen().start_button)
        self.pick("squat")
        self.enter(self.log().cards[0], (60, 8))
        self.tap(self.log().earlier)
        self.assertEqual(self.log().day_text.text, "Mon 21 Dec")
        for _ in range(3):
            self.tap(self.log().later)
        self.assertTrue(self.log().later.disabled)
        self.tap(self.log().earlier)
        self.tap(self.log().finish_button)
        self.assertEqual(self.app.summary().history[0]["training_date"], "2026-12-23")

    def test_workout_a_is_saved_with_its_template(self):
        self.join()
        self.log().begin(self.TODAY)
        self.tap(self.log().template_button)
        for card in self.log().cards:
            self.enter(card, (40, 10), (40, 10), (40, 10))
        self.tap(self.log().finish_button)
        workout = self.app.summary().history[0]
        self.assertEqual((workout["template_id"], len(workout["sets"]), self.app.summary().xp), ("workout_a", 9, 90))

    def test_failed_save_keeps_the_sets(self):
        self.join()
        self.log().begin(self.TODAY, exercise_id="squat")
        self.enter(self.log().cards[0], (60, 8))
        with mock.patch("repquest.features.finish_workout", side_effect=OSError("disk problem")):
            self.tap(self.log().finish_button)
        self.assertEqual(self.log().message.text, log_module.SAVE_ERROR)
        self.tap(self.log().finish_button)
        self.assertEqual(self.app.summary().xp, 10)

    def test_rest_timer(self):
        self.join()
        self.log().begin(self.TODAY, exercise_id="squat")
        rest, now = self.log().rest, [1000.0]
        with mock.patch.object(type(rest), "_now", staticmethod(lambda: now[0])):
            self.enter(self.log().cards[0], (60, 8), (60, 8), done=False)
            self.tap(self.log().cards[0].rows[0].tick)
            self.assertEqual(rest.time_text.text, "1:30")
            self.tap(rest.more)
            self.assertEqual(rest.time_text.text, "1:45")
            now[0] += 105
            rest._tick(0)
            self.assertEqual(rest.time_text.text, "Go!")
            now[0] += 5
            rest._tick(0)
        self.assertEqual((rest.running, rest.height), (False, 0))


class HistoryTest(FlowCase):
    def setUp(self):
        super().setUp()
        self.join()
        self.log_workout(("squat", 60, 8), ("squat", 60, 8), day="2026-12-22")
        self.log_workout(("bench_press", 40, 8), day="2026-11-30")

    def test_calendar(self):
        self.tap(self.open("progress").history_row)
        history = self.screen()
        self.assertEqual([day for day, cell in history.days.items() if cell.workouts], ["2026-12-22"])
        self.assertIn("Tue 22 Dec · 2 sets · 960 kg", self.texts())
        history.choose_day("2026-12-23")
        self.assertIn("No workout on this day", self.texts())
        self.tap(history.previous)
        self.assertIn("November 2026", self.texts())
        self.assertIn("Mon 30 Nov · 1 set · 320 kg", self.texts())
        self.tap(history.next)
        self.assertTrue(history.next.disabled)

    def test_edit_a_workout(self):
        old = self.app.summary().history[0]["workout_id"]
        self.open("progress", routes.HISTORY)
        self.app.open_screen(routes.WORKOUT, old)
        self.tap(self.screen().edit_button)
        self.enter(self.log().cards[0], (70, 5), done=False)
        self.tap(self.log().finish_button)
        self.assertEqual(self.app.current_screen, routes.WORKOUT)
        self.assertFalse(self.dialogs())
        history = self.app.summary().history
        self.assertEqual([(w["training_date"], w["sets"][0]["weight_kg"]) for w in history],
                         [("2026-12-22", 70), ("2026-11-30", 40)])
        self.assertEqual(self.app.summary().xp, 30)
        self.assertIn("70 kg × 5", self.texts())

    def test_delete_a_workout(self):
        self.open("progress", routes.HISTORY)
        self.app.open_screen(routes.WORKOUT, self.app.summary().history[0]["workout_id"])
        self.tap(self.screen().delete_button)
        self.answer("Cancel")
        self.assertEqual(len(self.app.summary().history), 2)
        self.tap(self.screen().delete_button)
        self.answer("Delete workout")
        self.assertEqual((len(self.app.summary().history), self.app.summary().xp), (1, 10))
        self.assertEqual(self.app.current_screen, routes.HISTORY)

    def test_do_it_again(self):
        self.open("progress", routes.WORKOUT, self.app.summary().history[0]["workout_id"])
        self.tap(self.screen().again_button)
        self.assertEqual(self.log().day_text.text, "Today")
        self.assertEqual([(row.weight.text, row.item["done"]) for row in self.log().cards[0].rows], [("60", False)] * 2)


class PlanTest(FlowCase):
    def test_plan_from_the_test_to_the_next_day(self):
        self.join()
        self.tap(self.open("training").create_button)
        plan = self.screen()
        for key, value in dict(push_ups=20, squats=30, plank_seconds=60, training_days=2).items():
            plan.steppers[key].set_value(value)
        self.tap(plan.create_button)
        self.app.go_back()
        self.assertIn("DAY 1 · NEXT", self.texts())
        self.tap(self.screen().day_cards[1].start_button)
        self.assertEqual(len(self.log().cards), 4)
        for card in self.log().cards:
            self.enter(card, (20, 10), (20, 10), (20, 10))
        self.tap(self.log().finish_button)
        self.close_dialogs()
        self.assertEqual(self.app.current_screen, "training")
        self.assertIn("DAY 2 · NEXT", self.texts())

    def test_own_plan(self):
        self.join()
        self.tap(self.open("training").add_day_button)
        day = self.screen()
        self.tap(day.save_button)
        self.assertEqual(day.message.text, "Add at least one exercise.")
        self.pick("squat", "leg_press")
        self.tap(day.steppers[0].plus)
        self.tap(day.save_button)
        self.assertEqual(self.app.current_screen, "training")
        self.tap(self.screen().add_day_button)
        self.pick("bench_press")
        self.tap(self.screen().save_button)
        plan = [(item["day_number"], item["exercise_id"], item["set_count"]) for item in self.app.summary().plan]
        self.assertEqual(plan, [(1, "squat", 4), (1, "leg_press", 3), (2, "bench_press", 3)])
        self.app.open_screen(routes.PLAN_DAY, 1)
        self.tap(self.screen().delete_button)
        self.answer("Delete day")
        self.assertEqual([(item["day_number"], item["exercise_id"]) for item in self.app.summary().plan],
                         [(1, "bench_press")])

    def test_left_changes_of_a_day_are_not_kept(self):
        self.join()
        self.open("training", routes.PLAN_DAY, 1)
        self.pick("squat")
        self.app.go_back()
        self.app.open_screen(routes.PLAN_DAY, 1)
        self.assertEqual(self.screen().items, [])


class ProgressTest(FlowCase):
    def test_charts_follow_the_workouts(self):
        self.join()
        self.assertIn("No workouts yet", self.texts(self.open("progress")))
        self.log_workout(("squat", 60, 10), day="2026-12-15")
        self.log_workout(("squat", 65, 10), ("bench_press", 40, 10), day="2026-12-22")
        progress = self.open("progress")
        self.assertEqual([value for _, value, _ in progress.week_chart.bars], [0, 0, 0, 0, 0, 0, 600, 1050])
        progress.measure_chips.choose("workouts")
        self.assertEqual([value for _, value, _ in progress.week_chart.bars][-2:], [1, 1])
        self.assertEqual(progress.strength_chart.points, [("2026-12-15", 60), ("2026-12-22", 65)])
        progress.exercise_chips.choose("bench_press")
        self.assertEqual(progress.strength_chart.points, [("2026-12-22", 40)])

    def test_body_weight(self):
        self.join()
        progress = self.open("progress")
        self.tap(progress.weight_button)
        dialog = self.dialog()
        dialog.field.text = "8"
        self.assertFalse(dialog.save())
        self.assertIn("between 20 and 400", dialog.message.text)
        dialog.field.text = "80.5"
        self.answer("Save")
        self.assertIn("80.5 kg", self.texts())

    def test_library_and_exercise(self):
        self.join()
        self.log_workout(("bench_press", 60, 10))
        library = self.open("training", routes.LIBRARY)
        library.search.text = "PRESS"
        self.assertIn("Best: 60 kg × 10", self.text())
        library.filter.choose("legs")
        self.assertEqual([row.text for row in reversed(library.results.children)], ["Leg Press"])
        library.search.text = "bench"
        self.assertIn("Nothing found", self.texts())
        library.filter.choose("all")
        self.tap(library.rows["bench_press"])
        text = self.text()
        for expected in ("60 kg × 10", "80 kg", "ESTIMATED 1 REP MAX", "Chest"):
            self.assertIn(expected, text)
        self.tap(self.screen().start_button)
        self.assertEqual(self.log().cards[0].item["exercise_id"], "bench_press")


class CharacterTest(FlowCase):
    def test_character_tab_and_awards(self):
        self.join()
        self.log_workout(*[("bench_press", 30, 10)] * 25)  # 250 XP is level 3.
        text = self.text(self.open("hero"))
        for expected in ("Athlete", "Level 3", "0 / 200 XP to level 4", "1 of 13 awards · Contender at level 6"):
            self.assertIn(expected, text)
        self.tap(self.screen().awards_row)
        self.assertEqual(len(self.screen().stage_cards), 6)
        self.assertIn("1 of 13", self.texts())
        self.assertIn("1 / 10", self.texts())

    def test_look_is_saved(self):
        self.join()
        dialog = self.open("hero").change_look()
        dialog.groups["skin"].choose("dark")
        dialog.groups["hair_style"].choose("bun")
        self.answer("Save")
        settings = self.app.summary().settings
        self.assertEqual((settings["skin"], settings["hair_style"], settings["hair_color"]), ("dark", "bun", "brown"))


class PeopleTest(FlowCase):
    def add(self, name):
        dialog = self.open("home", routes.SETTINGS).add_person()
        dialog.field.text = name
        self.answer("Add and switch")

    def test_friends_and_leaderboard(self):
        """Two people on one phone: request, accept, and both see the XP of this week only."""
        alex = self.join("Alex")
        self.log_workout(*[("squat", 60, 8)] * 5, day="2026-12-22")
        self.log_workout(*[("squat", 60, 8)] * 20, day="2026-12-20")  # Sunday, last week.
        self.assertIn("Train together", self.texts(self.open("progress", routes.LEADERBOARD)))
        self.add("Sam")
        self.log_workout(*[("squat", 60, 8)] * 9)
        board = self.open("progress", routes.LEADERBOARD)
        self.tap(board.friends_box.children[-1])
        self.assertIn("Request sent. Switch to Alex to accept it.", self.texts())
        self.app.use_person(alex)
        self.open("progress", routes.LEADERBOARD)
        self.tap(board.friends_box.children[-1])
        self.assertIn("Friends", self.texts(board.friends_box))
        texts = self.texts(board.board_box)
        self.assertEqual(texts, ["1", "Sam", "90 XP", "2", "Alex (you)", "50 XP"])
        self.tap(board.previous)
        self.assertEqual(self.texts(board.board_box), ["1", "Alex (you)", "200 XP", "2", "Sam", "0 XP"])
        self.tap(board.next)
        self.assertTrue(board.next.disabled)

    def test_same_xp_gives_the_same_rank(self):
        alex = self.join("Alex")
        self.add("Sam")
        from team.kelvin import social

        with self.app.open_data():
            social.send_friend_request(alex, self.app.active_user_id)
            social.accept_friend_request(self.app.active_user_id, alex)
        board = self.open("progress", routes.LEADERBOARD)
        self.assertEqual(self.texts(board.board_box)[::3], ["1", "1"])

    def test_every_person_has_their_own_data(self):
        alex = self.join("Alex")
        self.log_workout(("squat", 60, 8))
        self.log().begin(self.TODAY, exercise_id="squat")
        self.enter(self.log().cards[0], (70, 5))
        self.add("Sam")
        self.assertEqual((self.app.active_name, self.app.current_screen), ("Sam", "home"))
        self.assertEqual((self.app.summary().history, self.app.summary().draft), ([], None))
        self.tap(self.screen().start_button)
        self.assertEqual(self.log().cards, [])
        self.tap(self.open("home", routes.SETTINGS).people_rows[alex])
        self.assertEqual(self.app.summary().draft["exercises"][0]["sets"][0]["weight"], "70")
        self.assertEqual(self.app.summary().xp, 10)

    def test_rename_settings_and_delete(self):
        self.join("Alex")
        settings = self.open("home", routes.SETTINGS)
        dialog = settings.rename()
        dialog.field.text = ""
        self.assertFalse(dialog.save())
        dialog.field.text = "Alexis"
        self.answer("Save")
        self.assertEqual(self.app.active_name, "Alexis")
        self.tap(settings.goal.plus)
        settings.rest.choose(120)
        saved = self.app.summary().settings
        self.assertEqual((saved["weekly_goal"], saved["rest_seconds"]), (4, 120))
        settings.delete()
        self.answer("Delete profile")
        self.assertEqual(self.app.current_screen, routes.WELCOME)

    def test_database_screen_opens_with_five_taps_on_the_version(self):
        self.join()
        settings = self.open("home", routes.SETTINGS)
        for _ in range(4):
            self.tap(settings.version_row)
        self.assertEqual(self.app.current_screen, routes.SETTINGS)
        self.tap(settings.version_row)
        self.assertEqual(self.app.current_screen, routes.DATABASE)
        self.assertIn("Ready · 11 tables", self.texts())


class BackTest(FlowCase):
    def back(self):
        """The Back button of Android."""
        return self.app._on_keyboard(Window, 27)

    def test_back_closes_a_dialog_first(self):
        self.join()
        self.log_workout(("squat", 60, 8))
        self.open("progress", routes.WORKOUT, self.app.summary().history[0]["workout_id"])
        self.screen().delete()
        with mock.patch.object(ModalView, "dismiss") as dismiss:
            self.assertTrue(self.back())
        dismiss.assert_called_once()
        self.assertEqual(self.app.current_screen, routes.WORKOUT)

    def test_back_goes_up_and_leaves_the_app_only_on_today(self):
        self.join()
        self.open("hero", routes.AWARDS)
        self.assertTrue(self.back())
        self.assertEqual(self.app.current_screen, "hero")
        self.assertTrue(self.back())
        self.assertEqual(self.app.current_screen, "home")
        self.assertFalse(self.back())

    def test_leaving_the_workout_keeps_it(self):
        self.join()
        self.log().begin(self.TODAY, exercise_id="squat")
        self.assertIsNone(self.app.bottom_bar.parent)
        self.assertTrue(self.back())
        self.assertIsNotNone(self.app.bottom_bar.parent)
        self.assertIn("Workout in progress", self.texts())


class ProblemTest(FlowCase):
    def test_unreadable_data_shows_a_message_on_every_tab(self):
        self.join()
        with mock.patch("team.mehmet_arif.integration.prepare_database", side_effect=OSError("broken file")):
            for tab in ("home", "training", "progress", "hero"):
                with self.subTest(tab=tab):
                    self.assertIn("Your data could not be read", self.texts(self.open(tab)))
        self.assertIn("Hi, Alex", self.texts(self.open("home")))

    def test_failed_start_saves_nothing(self):
        welcome = self.screen()
        welcome.name_field.text = "Alex"
        with mock.patch.object(store, "create_person", side_effect=OSError("disk problem")):
            self.tap(welcome.start_button)
        self.assertEqual(self.app.current_screen, routes.WELCOME)
        self.assertTrue(welcome.message.text)


class LayoutTest(FlowCase):
    def test_result_fits_with_large_text(self):
        self.join()
        for scale in (1.0, 2.0):
            self.at_scale(scale)
            result = self.log_workout(*[("overhead_triceps_extension", 200, 12)] * 12)
            view = ResultView(result)
            view.remove_widget(view.page)
            view.page.size = (dp(320), dp(568))
            settle(view.page)
            with self.subTest(scale=scale):
                self.assert_fits(view.page)


if __name__ == "__main__":
    unittest.main()
