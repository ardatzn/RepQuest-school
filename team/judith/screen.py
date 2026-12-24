"""Judith Ilunga's screen: the workout that is being logged.

Opened from Today → Start workout and Training → Start. Every exercise has a card with its sets. A set counts when it
is ticked. The workout is saved while it is typed in, so closing the app loses nothing. Finish saves it for good and
shows the XP.
"""

from __future__ import annotations

from datetime import date, timedelta

from kivy.app import App
from kivy.clock import Clock
from kivy.logger import Logger
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from repquest import features, routes, stats, store, theme
from repquest.demo_data import WORKOUT_A
from repquest.ui.forms import FormField, message_label
from repquest.ui.result import ResultView
from repquest.ui.student import StudentScreen
from repquest.ui.widgets import (
    Dialog, Icon, IconButton, Panel, QuestButton, Surface, Text, TextButton, caption, column, confirm, count_text,
    empty_state, label, rebuild, row, title,
)
from team.duru.gamification import XP_PER_SET
from team.judith import draft as drafts
from team.judith.assignment import ASSIGNMENT

SAVE_ERROR = "The workout could not be saved. Your sets are still here, please try again."
NOTHING_DONE = "Tick at least one set first."
WRONG_SET = "Enter the reps first"
SAVE_DELAY = 0.6  # Seconds after the last key press
MAX_REST = 600


class SetRow(BoxLayout):
    """One set: its number, the weight, the reps and the tick."""

    def __init__(self, number: int, item: dict, card: "ExerciseCard", **kwargs):
        super().__init__(size_hint_y=None, height=dp(48), spacing=dp(8), **kwargs)
        self.item, self.card, self.screen = item, card, card.screen
        self._showing = False
        middle = {"center_y": 0.5}
        self.number = Text(str(number), theme.BUTTON, theme.TEXT_SECONDARY, halign="center", size_hint_x=None,
                           width=dp(24), pos_hint=middle)
        self.weight = FormField("0", numbers="float", center=True, text=item["weight"], pos_hint=middle)
        self.reps = FormField("0", numbers="int", center=True, text=item["reps"], pos_hint=middle)
        self.tick = IconButton("check", self.toggle, size=46, pos_hint=middle)
        for widget in (self.number, self.weight, self.reps, self.tick):
            self.add_widget(widget)
        self.bind(minimum_height=self.setter("height"))
        self.weight.bind(text=self._typed)
        self.reps.bind(text=self._typed)
        self._show_done()

    def show_values(self) -> None:
        """Show numbers that did not come from the keyboard."""
        self._showing = True
        self.weight.text, self.reps.text = self.item["weight"], self.item["reps"]
        self._showing = False

    def _typed(self, *_args) -> None:
        if self._showing:
            return
        self.item.pop("filled", None)
        self.item["weight"], self.item["reps"] = self.weight.text, self.reps.text
        if self.item["done"] and drafts.read_set(self.item) is None:
            self.item["done"] = False
            self._show_done()
        self.screen.changed()

    def toggle(self) -> None:
        """Mark the set as done, or as not done again."""
        if not self.item["done"] and drafts.read_set(self.item) is None:
            self.screen.say(WRONG_SET)
            self.reps.focus = True
            return
        self.item["done"] = not self.item["done"]
        self.weight.focus = self.reps.focus = False
        self._show_done()
        if self.item["done"]:
            self.card.fill_next_set(self.item)
            self.screen.set_done()
        self.screen.changed()

    def _show_done(self) -> None:
        done = self.item["done"]
        self.tick._normal = theme.PRIMARY if done else theme.SURFACE_VARIANT
        self.tick.set_surface(fill=self.tick._normal)
        self.tick.icon.color = theme.ON_PRIMARY if done else theme.OUTLINE
        self.number.color = theme.PRIMARY if done else theme.TEXT_SECONDARY


class ExerciseCard(Panel):
    """One exercise of the workout with all its sets."""

    def __init__(self, item: dict, last: list, screen: "WorkoutLogScreen", **kwargs):
        super().__init__(padding=(dp(14), dp(12), dp(14), dp(8)), spacing=dp(8), **kwargs)
        self.item, self.screen = item, screen
        exercise_id = item["exercise_id"]
        texts = column(title(stats.exercise_name(exercise_id)), spacing=1)
        if last:
            texts.add_widget(label("Last: " + ", ".join(map(stats.set_text, last)), theme.TEXT_SECONDARY))
        self.remove_button = IconButton("close", self.remove, theme.TEXT_SECONDARY, size=40, icon_size=20)
        self.add_widget(row(texts, self.remove_button, align="top", spacing=8))
        names = BoxLayout(size_hint_y=None, spacing=dp(8))
        names.bind(minimum_height=names.setter("height"))
        for text, width in (("SET", 24), ("KG", None), ("REPS", None), ("DONE", 46)):
            head = caption(text, halign="center")
            if width:
                head.size_hint_x, head.width = None, dp(width)
            names.add_widget(head)
        self.add_widget(names)
        self.sets_box = column(spacing=8)
        self.add_widget(self.sets_box)
        self.remove_set_button = TextButton("Remove set", self.remove_set, color=theme.TEXT_SECONDARY)
        self.add_button = TextButton("Add set", self.add_set, icon="add")
        self.add_widget(row(self.add_button, BoxLayout(size_hint_y=None, height=1), self.remove_set_button))
        self._show_sets()

    def _show_sets(self) -> None:
        self.rows = [SetRow(number, item, self) for number, item in enumerate(self.item["sets"], start=1)]
        rebuild(self.sets_box, self.rows)

    def fill_next_set(self, done: dict) -> None:
        drafts.fill_next_set(self.item, done)
        for line in self.rows:
            line.show_values()

    def add_set(self) -> None:
        drafts.add_set(self.item)
        self._show_sets()
        self.screen.changed()

    def remove_set(self) -> None:
        """Remove the last set. Without sets the exercise goes too."""
        if len(self.item["sets"]) > 1:
            self.item["sets"].pop()
            self._show_sets()
            self.screen.changed()
        else:
            self.remove()

    def remove(self) -> None:
        def action() -> None:
            self.screen.remove_exercise(self.item)

        if any(item["done"] for item in self.item["sets"]):
            confirm("Remove this exercise?", "Its ticked sets are removed too.", "Remove", action)
        else:
            action()


class RestBar(Surface, BoxLayout):
    """Counts down the rest between two sets. It takes no space while nobody rests."""

    def __init__(self, **kwargs):
        super().__init__(size_hint_y=None, height=0, opacity=0, padding=(dp(16), dp(6)), spacing=dp(6), **kwargs)
        self.init_surface(theme.PROGRESSION_SOFT, radius=0)
        self._event = None
        self._end = 0.0
        middle = {"center_y": 0.5}
        self.time_text = Text("", theme.TITLE, theme.TEXT_PRIMARY, pos_hint=middle)
        self.more = TextButton("+15 s", lambda: self.add(15), color=theme.TEXT_PRIMARY, pos_hint=middle)
        self.skip = TextButton("Skip", self.stop, color=theme.TEXT_PRIMARY, pos_hint=middle)
        self._parts = (Icon("timer", 22, theme.PROGRESSION, pos_hint=middle), self.time_text, self.more, self.skip)

    @property
    def running(self) -> bool:
        return self._event is not None

    @staticmethod
    def _now() -> float:
        import time

        return time.time()  # Also counts while the phone is locked, unlike the clock of Kivy.

    def start(self, seconds: int) -> None:
        self.stop()
        self._end = self._now() + seconds
        for part in self._parts:
            self.add_widget(part)
        self.height, self.opacity = max(dp(52), self.minimum_height), 1
        self._event = Clock.schedule_interval(self._tick, 0.25)
        self._tick(0)

    def add(self, seconds: int) -> None:
        self._end = min(self._end + seconds, self._now() + MAX_REST)
        self._tick(0)

    def _tick(self, _dt) -> None:
        left = self._end - self._now()
        if left <= -4:  # "Go!" stays for a moment.
            self.stop()
        elif left <= 0:
            self.time_text.text = "Go!"
        else:
            whole = int(left + 0.999)
            self.time_text.text = f"{whole // 60}:{whole % 60:02d}"

    def stop(self) -> None:
        if self._event:
            self._event.cancel()
        self._event = None
        self.clear_widgets()
        self.height, self.opacity = 0, 0


class WorkoutLogScreen(StudentScreen):
    assignment = ASSIGNMENT
    page_title = "Workout"

    def top_actions(self) -> list:
        self.discard_button = IconButton("delete", self.discard, theme.TEXT_SECONDARY)
        return [self.discard_button]

    def build_body(self, body_box) -> None:
        self.draft: dict | None = None
        self.user_id = ""
        self.history: list = []
        self.cards: list[ExerciseCard] = []
        self._save_event = Clock.create_trigger(lambda _dt: self.save_draft(), SAVE_DELAY)
        self.day_text = Text("", theme.BUTTON, theme.TEXT_PRIMARY, halign="center")
        self.earlier = IconButton("chevron_left", lambda: self.move_day(-1), fill=theme.SURFACE)
        self.later = IconButton("chevron_right", lambda: self.move_day(1), fill=theme.SURFACE)
        self.cards_box = column(spacing=12)
        self.start_box = column(spacing=10)
        self.add_button = QuestButton("Add exercise", icon="add",
                                      on_release=lambda: App.get_running_app().open_screen(routes.LIBRARY, "pick"))
        for widget in (row(self.earlier, self.day_text, self.later), self.start_box, self.cards_box, self.add_button):
            body_box.add_widget(widget)
        self._scroll = body_box.parent
        # The rest timer and Finish stay at the bottom of the screen.
        self.rest = RestBar()
        self.message = message_label(theme.WARNING)
        self.finish_button = QuestButton("Finish workout", primary=True, on_release=self.finish)
        bottom = Panel(self.message, self.finish_button, radius=0, padding=(dp(16), dp(10), dp(16), dp(12)),
                       spacing=dp(8))
        self.root_box.add_widget(self.rest)
        self.root_box.add_widget(bottom)

    # Starting and opening --------------------------------------------------------------------------------------------

    def begin(self, day: str, plan_day: int | None = None, workout: dict | None = None, edit: bool = False,
              exercise_id: str | None = None) -> None:
        """Start a workout: empty, from a training day of the plan, from a finished workout or with one exercise.

        Another workout that is not finished yet is never lost without a question.
        """
        app = App.get_running_app()

        def start() -> None:
            with app.open_data():
                summary = features.read_summary(app.active_user_id, app.today())
                if plan_day is not None:
                    draft = drafts.draft_from_plan(day, plan_day, summary.plan_days()[plan_day], summary.history)
                elif workout is not None:
                    draft = drafts.draft_from_workout(workout, day, edit)
                else:
                    draft = drafts.new_draft(day)
                    if exercise_id:
                        drafts.add_exercise(draft, exercise_id, summary.history)
                store.save_draft(app.active_user_id, draft)
            self.rest.stop()
            self.draft = None
            self.resume()

        old = app.summary().draft
        if old and old["exercises"]:
            Dialog("You have a workout in progress",
                   label(f"{stats.day_name(old['day'], app.today())} · {count_text(len(old['exercises']), 'exercise')}"),
                   buttons=[("Continue it", self.resume, "primary"), ("Discard it and start new", start, "danger"),
                            ("Cancel", None, "plain")]).open()
        else:
            start()

    def resume(self) -> None:
        App.get_running_app().open_screen(routes.LOG)

    def refresh(self) -> None:
        app = App.get_running_app()
        if self.draft is not None and self.user_id == app.active_user_id:
            self._show()  # Back from the exercise library.
            return
        summary = self.summary()
        self.user_id = app.active_user_id
        self.history = summary.history if summary else []
        self.draft = (summary.draft if summary else None) or drafts.new_draft(app.today())
        self.rest_seconds = summary.settings["rest_seconds"] if summary else 90
        self.message.text = ""
        self._scroll.scroll_y = 1
        self._show()

    def _show(self) -> None:
        """Show the whole draft."""
        app = App.get_running_app()
        self.cards = [ExerciseCard(item, stats.last_sets(self._earlier(), item["exercise_id"]), self)
                      for item in self.draft["exercises"]]
        rebuild(self.cards_box, self.cards)
        rebuild(self.start_box, [] if self.cards else self._start_choices(app))
        self._show_day()
        self._show_finish()

    def _earlier(self) -> list:
        """The history without the workout that is being edited."""
        return [workout for workout in self.history if workout["workout_id"] != self.draft["replaces"]]

    def _start_choices(self, app) -> list:
        """What an empty workout offers."""
        choices = [empty_state("dumbbell", "What do you train today?" if self.draft["day"] == app.today()
                               else "What did you train?")]
        if self.history:
            last = self.history[0]
            self.repeat_button = QuestButton(f"Repeat {stats.workout_title(last)}", icon="history",
                                             on_release=lambda: self.repeat(last))
            choices.append(self.repeat_button)
        else:
            self.template_button = QuestButton(f"Use {WORKOUT_A.name}", icon="list", on_release=self.use_template)
            choices.append(self.template_button)
        return choices

    def use_template(self) -> None:
        drafts.fill_from_template(self.draft, WORKOUT_A, self._earlier())
        self._show()
        self.changed()

    def repeat(self, workout: dict) -> None:
        self.draft["exercises"] = drafts.draft_from_workout(workout, self.draft["day"])["exercises"]
        self._show()
        self.changed()

    # Changes ---------------------------------------------------------------------------------------------------------

    def exercise_ids(self) -> list[str]:
        """The exercises that the library shows as already added."""
        return [item["exercise_id"] for item in self.draft["exercises"]]

    def add_exercises(self, exercise_ids: list[str]) -> None:
        """Called by the exercise library."""
        for exercise_id in exercise_ids:
            drafts.add_exercise(self.draft, exercise_id, self._earlier())
        self.changed()
        Clock.schedule_once(lambda _dt: setattr(self._scroll, "scroll_y", 0), 0.25)

    def remove_exercise(self, item: dict) -> None:
        self.draft["exercises"] = [other for other in self.draft["exercises"] if other is not item]
        self._show()
        self.changed()

    def move_day(self, days: int) -> None:
        """Log the workout for another day, up to today."""
        day = date.fromisoformat(self.draft["day"]) + timedelta(days=days)
        if day.isoformat() <= App.get_running_app().today():
            self.draft["day"] = day.isoformat()
            self._show_day()
            self.changed()

    def _show_day(self) -> None:
        today = App.get_running_app().today()
        self.day_text.text = stats.day_name(self.draft["day"], today)
        self.later.disabled = self.draft["day"] >= today
        self.later.opacity = 0.35 if self.later.disabled else 1

    def changed(self) -> None:
        """Save the draft soon and show how many sets are done."""
        self.message.text = ""
        self._show_finish()
        self._save_event()

    def say(self, text: str) -> None:
        self.message.text = text

    def set_done(self) -> None:
        """Start the rest, unless this was the last set or a finished workout is being edited."""
        self.rest.stop()
        if self.draft["replaces"] is None and not all(
                item["done"] for exercise in self.draft["exercises"] for item in exercise["sets"]):
            self.rest.start(self.rest_seconds)

    def _show_finish(self) -> None:
        count = len(drafts.done_sets(self.draft))
        verb = "Save changes" if self.draft["replaces"] else "Finish workout"
        self.finish_button.label.text = f"{verb} · +{count * XP_PER_SET} XP" if count else verb

    def save_draft(self) -> None:
        """Keep the workout in the database. An empty new workout is not kept."""
        self._save_event.cancel()
        if self.draft is None or not self.user_id:
            return
        try:
            with App.get_running_app().open_data():
                store.save_draft(self.user_id, self.draft if self.draft["exercises"] else None)
        except Exception:
            Logger.exception("WorkoutLog: the unfinished workout could not be saved")

    def forget_draft(self) -> None:
        self._save_event.cancel()
        self.rest.stop()
        self.draft = None

    def leave(self) -> None:
        self.save_draft()
        app = App.get_running_app()
        if routes.LOG not in [entry for tab in ("home", "training", "progress", "hero")
                              for entry in app.nav.stack_of(tab)]:
            self.draft = None  # Read it again next time, because another screen can change the history.

    # Finishing -------------------------------------------------------------------------------------------------------

    def discard(self) -> None:
        def action() -> None:
            app, user_id = App.get_running_app(), self.user_id
            self.forget_draft()
            with app.open_data():
                store.save_draft(user_id, None)
            app.go_back()

        if self.draft["exercises"]:
            editing = self.draft["replaces"]
            confirm("Discard the changes?" if editing else "Discard this workout?",
                    "The finished workout stays as it was." if editing else "The sets you entered are deleted.",
                    "Discard", action)
        else:
            action()

    def finish(self) -> None:
        """Ask about sets that are not ticked and save the workout."""
        done, still_open = drafts.done_sets(self.draft), drafts.open_sets(self.draft)
        if not done and not still_open:
            self.say(NOTHING_DONE)
        elif still_open:
            buttons = [(f"Tick and save all {len(done) + len(still_open)}", lambda: self._tick_all(still_open), "primary")]
            if done:
                buttons.append((f"Save only the {count_text(len(done), 'ticked set')}", self._save, "plain"))
            Dialog("Did you do every set?", label(f"{count_text(len(still_open), 'set')} not ticked yet."),
                   buttons=[*buttons, ("Back to workout", None, "plain")]).open()
        else:
            self._save()

    def _tick_all(self, still_open: list) -> None:
        for item in still_open:
            item["done"] = True
        self._save()

    def _save(self) -> None:
        app = App.get_running_app()
        self._save_event.cancel()
        try:
            with app.open_data():
                result = features.finish_workout(self.user_id, drafts.done_sets(self.draft), self.draft["day"],
                                                 app.today(), self.draft["plan_day"], self.draft["replaces"],
                                                 self.draft["template_id"])
        except Exception:  # The app must stay open; the log has the details.
            Logger.exception("WorkoutLog: the workout could not be saved")
            self._show()
            self.say(SAVE_ERROR)
            return
        edited = self.draft["replaces"] is not None
        self.forget_draft()
        app.nav.current[1:] = []
        if edited:
            app.nav.push(routes.route(routes.WORKOUT, result.workout_id))
        app._show("right")
        if not edited:
            app.manager.get_screen("home").show_today()
            self.result_view = ResultView(result)
            self.result_view.open()
