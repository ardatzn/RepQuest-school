"""Arda Tözün's screen: Fitness Level Test and Personal Workout Plan.

Opened from Training → Level test. Four answers give the fitness level and a weekly plan. The plan is then the start of
every workout in the Training tab.
"""

from __future__ import annotations

from kivy.app import App
from kivy.clock import Clock
from kivy.logger import Logger

from repquest import store, theme
from repquest.ui.cards import plan_day_card
from repquest.ui.forms import Stepper, message_label
from repquest.ui.student import StudentScreen
from repquest.ui.widgets import Panel, QuestButton, Text, caption, column, confirm, label, rebuild, title
from team.arda import plan_generator
from team.arda.assignment import ASSIGNMENT
from team.mehmet_arif import integration

CREATE_TEXT, REPLACE_TEXT = "Create my plan", "Create a new plan"
LOAD_ERROR = "The saved plan could not be read. Close the app and try again."
SAVE_ERROR = "The plan could not be saved. Please try again."


class FitnessPlanScreen(StudentScreen):
    assignment = ASSIGNMENT
    page_title = "Level test"

    def build_body(self, body_box) -> None:
        self._shown_user_id: str | None = None
        self.has_plan = False
        self.steppers = {
            question.key: Stepper(question.start, question.minimum, question.maximum, question.step, question.unit)
            for question in plan_generator.QUESTIONS
        }
        self.create_button = QuestButton(CREATE_TEXT, primary=True, on_release=self.ask_and_create)
        self.message = message_label(theme.WARNING)
        self.result_box = column(spacing=12)
        for question in plan_generator.QUESTIONS:
            body_box.add_widget(Panel(title(question.text), self.steppers[question.key]))
        for widget in (self.message, self.create_button, self.result_box):
            body_box.add_widget(widget)
        self._scroll = body_box.parent

    # Actions ---------------------------------------------------------------------------------------------------------

    def answers(self) -> dict:
        return {key: stepper.value for key, stepper in self.steppers.items()}

    def refresh(self) -> None:
        """Show the saved plan of the active person. Another person also starts the test again."""
        user_id = App.get_running_app().active_user_id
        summary = self.summary()
        if summary is None:
            self.message.text = LOAD_ERROR
            rebuild(self.result_box, [])
            return
        self.message.text = ""
        if user_id != self._shown_user_id:
            self._shown_user_id = user_id
            self._scroll.scroll_y = 1
            for question in plan_generator.QUESTIONS:
                self.steppers[question.key].set_value(question.start)
            self.steppers["training_days"].set_value(max(summary.plan_days(), default=summary.settings["weekly_goal"]))
        self.has_plan = bool(summary.plan)
        self.create_button.label.text = REPLACE_TEXT if self.has_plan else CREATE_TEXT
        rebuild(self.result_box, self._result(summary) if self.has_plan and summary.fitness_level else [])

    @staticmethod
    def _result(summary) -> list:
        training = plan_generator.TRAINING_BY_LEVEL[summary.fitness_level]
        return [Panel(caption("YOUR LEVEL"), Text(summary.fitness_level.capitalize(), theme.HEADLINE, theme.PRIMARY),
                      label(f"{training.sets} sets of about {training.reps} reps for each exercise")),
                *(plan_day_card(number, items, number == summary.next_plan_day())
                  for number, items in summary.plan_days().items())]

    def ask_and_create(self) -> None:
        """A new plan replaces the old one, so a person with a plan is asked first."""
        if self.has_plan:
            confirm("Replace your plan?", "The training days you have now are replaced.", "Replace", self.create_plan,
                    danger=False)
        else:
            self.create_plan()

    def create_plan(self) -> None:
        """Rate the answers, build the plan and save both. An older plan of this person is replaced."""
        app, answers = App.get_running_app(), self.answers()
        try:
            with app.open_data():
                level = plan_generator.assess_fitness_level(answers)
                plan = plan_generator.generate_plan(app.active_user_id, level, answers["training_days"])
                integration.save_level_and_plan(app.active_user_id, level, plan, app.today())
                store.save_settings(app.active_user_id, next_plan_day=1)
        except Exception:
            Logger.exception("FitnessPlan: the plan could not be saved")
            self.message.text = SAVE_ERROR
            return
        self.refresh()
        # The result is then on the screen without scrolling by hand.
        self._heights: list[float] = []
        Clock.unschedule(self._scroll_to_plan)
        Clock.schedule_interval(self._scroll_to_plan, 0)

    def _scroll_to_plan(self, _dt) -> bool:
        """Put the top of the plan at the top of the view. ``ScrollView.scroll_to`` shows the end of a long plan.

        Runs every frame until the new lines have their final size, which takes longer on a slow phone.
        """
        content = self._scroll.children[0]
        self._heights.append(content.height)
        if len(self._heights) < 6 or len(set(self._heights[-6:])) > 1:
            return True
        hidden = content.height - self._scroll.height
        if hidden > 0:
            below = self.result_box.top - content.y - self._scroll.height
            self._scroll.scroll_y = max(0.0, min(1.0, below / hidden))
        return False
