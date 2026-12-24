"""The Today tab: the character, the week, the workouts of the chosen day and what to train next."""

from __future__ import annotations

from datetime import date, timedelta

from kivy.app import App
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.utils import escape_markup

from repquest import routes, stats, theme
from repquest.features import Summary
from repquest.navigation import HERO, HOME
from repquest.ui.avatar import CharacterView
from repquest.ui.cards import level_texts, plan_day_card, workout_card
from repquest.ui.student import AppScreen, load_error
from repquest.ui.widgets import (
    Badge, Card, IconButton, IconTile, ListRow, Panel, QuestButton, Text, caption, column, count_text,
    empty_state, label, rebuild, row, section, tab_page, title,
)


class DayButton(ButtonBehavior, BoxLayout):
    """One day of the week strip. A trained day is filled, today has a ring and the chosen day a line under it."""

    def __init__(self, day: date, trained: bool, today: date, selected: bool, on_release, **kwargs):
        super().__init__(orientation="vertical", size_hint_y=None, height=dp(72), spacing=dp(5), **kwargs)
        self.day, self.trained = day, trained
        future = day > today
        self.add_widget(caption(f"{day:%a}"[0], theme.TEXT_PRIMARY if selected else theme.TEXT_SECONDARY,
                                halign="center"))
        color = theme.ON_PRIMARY if trained else theme.OUTLINE if future else theme.TEXT_PRIMARY
        self.circle = IconTile("check", color, theme.PRIMARY if trained else theme.SURFACE_VARIANT, 36,
                               pos_hint={"center_x": 0.5})
        self.circle._radius = dp(18)
        if not trained:
            self.circle.remove_widget(self.circle.icon)
            self.circle.add_widget(Text(str(day.day), theme.LABEL, color, wrap=False,
                                        pos_hint={"center_x": 0.5, "center_y": 0.5}))
        if day == today:
            self.circle.set_surface(border=theme.PRIMARY, border_width=2)
        self.add_widget(self.circle)
        mark = Panel(fill=theme.PRIMARY if selected else theme.CLEAR, padding=0, radius=2, size_hint_x=None,
                     width=dp(16), pos_hint={"center_x": 0.5})
        mark.height = dp(3)
        self.add_widget(mark)
        self.bind(minimum_height=self.setter("height"))
        if not future:
            self.bind(on_release=lambda *_: on_release())


class HomeScreen(AppScreen):
    def __init__(self, **kwargs):
        super().__init__(name=HOME.root, **kwargs)
        root, self.content = tab_page()
        self.add_widget(root)
        self.scroll = root
        self.character = CharacterView(glow=False, size_hint=(None, None), size=(dp(128), dp(152)))
        self.selected_day: str | None = None  # None is today, also after midnight.
        self._person = ""

    def refresh(self) -> None:
        app = App.get_running_app()
        if self._person != app.active_user_id:
            self._person, self.selected_day = app.active_user_id, None
        summary = self.summary()
        if summary is None:
            rebuild(self.content, [load_error()])
            return
        if self.character.parent:
            self.character.parent.remove_widget(self.character)
        self.character.show(summary)
        today = app.today()
        now = date.fromisoformat(today)
        self.level_card = Card(
            row(self.character, column(*level_texts(summary), spacing=6), spacing=14),
            padding=(dp(10), dp(8), dp(16), dp(8)), on_release=lambda: app.select_tab(HERO.key))
        rebuild(self.content, [
            row(column(Text(f"Hi, {escape_markup(app.active_name)}", theme.HEADLINE, theme.TEXT_PRIMARY),
                       label(f"{now:%A}, {now.day} {now:%B}", theme.TEXT_SECONDARY), spacing=0),
                IconButton("settings", lambda: app.open_screen(routes.SETTINGS), fill=theme.SURFACE)),
            self.level_card,
            self._week_card(summary, now),
            *self._day_section(summary, today),
            *self._next_section(summary, today),
        ])

    def show_today(self) -> None:
        """Go back to today at the top of the page, for example after a finished workout."""
        self.selected_day = None
        self.scroll.scroll_y = 1

    # Week -----------------------------------------------------------------------------------------------------------

    def _week_card(self, summary: Summary, now: date) -> Panel:
        shown = date.fromisoformat(self.selected_day) if self.selected_day else now
        monday = stats.monday_of(now)
        trained = stats.training_days(summary.history)
        days = [monday + timedelta(days=n) for n in range(7)]
        self.day_buttons = [DayButton(day, day.isoformat() in trained, now, day == shown,
                                      lambda day=day: self.choose_day(day.isoformat())) for day in days]
        done, goal = sum(button.trained for button in self.day_buttons), summary.settings["weekly_goal"]
        streak = Badge(count_text(summary.streak, "day"), theme.WARNING if summary.streak else theme.TEXT_SECONDARY,
                       icon="fire")
        return Panel(
            row(column(title("This week"),
                       label(f"{done} of {count_text(goal, 'day')}" + (" · Goal reached" if done >= goal else ""),
                             theme.PRIMARY if done >= goal else theme.TEXT_SECONDARY), spacing=0), streak),
            row(*self.day_buttons, spacing=0, align="top"),
        )

    def choose_day(self, day: str) -> None:
        """Show the workouts of another day of this week."""
        self.selected_day = None if day == App.get_running_app().today() else day
        position = self.scroll.scroll_y
        self.refresh()
        self.scroll.scroll_y = position

    # The chosen day -------------------------------------------------------------------------------------------------

    def _day_section(self, summary: Summary, today: str) -> list:
        day = self.selected_day or today
        name = stats.day_name(day, today)
        workouts = summary.workouts_on(day)
        log = App.get_running_app().manager.get_screen(routes.LOG)
        widgets = [section(name, label(count_text(len(workouts), "workout"), theme.TEXT_SECONDARY, wrap=False)
                           if workouts else None)]
        widgets += [workout_card(workout) for workout in workouts]
        if summary.draft:
            exercises = len(summary.draft["exercises"])
            widgets.append(ListRow("Workout in progress", lambda: log.resume(),
                                   f"{stats.day_name(summary.draft['day'], today)} · {count_text(exercises, 'exercise')}",
                                   icon="timer"))
            self.start_button = QuestButton("Continue workout", primary=True, icon="play", on_release=log.resume)
        else:
            text = "Start workout" if day == today else f"Log workout for {name}"
            if workouts and day == today:
                text = "Start another workout"
            self.start_button = QuestButton(text, primary=not workouts, icon="add", on_release=lambda: log.begin(day))
        if not workouts and not summary.draft and day == today and summary.plan:  # The plan says what to do today.
            self.start_button.set_primary(False)
            self.start_button.label.text = "Start empty workout"
            return [*widgets, self._plan_card(summary, True, "NEXT IN YOUR PLAN"), self.start_button]
        if not workouts and not summary.draft:
            widgets.append(empty_state("dumbbell", "No workout logged", "", self.start_button))
        else:
            widgets.append(self.start_button)
        return widgets

    # What comes next ------------------------------------------------------------------------------------------------

    def _next_section(self, summary: Summary, today: str) -> list:
        if not summary.plan:
            return [ListRow("Get a training plan", lambda: App.get_running_app().open_screen(routes.PLAN),
                            "Take the level test", icon="list")]
        if summary.workouts_on(today):
            return [section("Next in your plan"), self._plan_card(summary, False)]
        return []

    @staticmethod
    def _plan_card(summary: Summary, now: bool, heading: str = "") -> Panel:
        number = summary.next_plan_day()
        return plan_day_card(number, summary.plan_days()[number], now, heading=heading)

