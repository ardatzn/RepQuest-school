"""The training calendar with the workouts of a month, and one finished workout with Edit and Delete."""

from __future__ import annotations

import calendar
from datetime import date

from kivy.app import App
from kivy.logger import Logger
from kivy.metrics import dp
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget

from repquest import routes, stats, store, theme
from repquest.ui.cards import workout_card
from repquest.ui.student import AppScreen, load_error
from repquest.ui.widgets import (
    Badge, Card, IconButton, Panel, Press, QuestButton, StatTile, Surface, caption, child_page, column, confirm,
    count_text, empty_state, label, rebuild, row, section, tile_grid, title,
)
from team.duru.gamification import XP_PER_SET

DELETE_ERROR = "The workout could not be deleted. Please try again."


class CalendarDay(Press, Surface, Label):
    """A day of the month. A trained day is filled with the accent color."""

    def __init__(self, day: date, workouts: int, today: date, selected: bool, on_release, **kwargs):
        color = theme.ON_PRIMARY if workouts else theme.OUTLINE if day > today else theme.TEXT_BODY
        size = theme.font_px(theme.LABEL.size)
        super().__init__(text=str(day.day), font_name=theme.FONT, font_size=size, color=color, size_hint_y=None,
                         height=max(dp(42), size * 1.5), **kwargs)
        self.day, self.workouts = day, workouts
        fill = theme.PRIMARY if workouts else theme.CLEAR
        border = theme.TEXT_PRIMARY if selected else theme.PRIMARY if day == today else None
        self.init_surface(fill if workouts or not border else theme.SURFACE, border, 2, theme.RADIUS_SMALL)
        if day <= today:
            self.init_press(on_release, self._fill_color.rgba, theme.SURFACE_PRESSED)


class HistoryScreen(AppScreen):
    def __init__(self, **kwargs):
        super().__init__(name=routes.HISTORY, **kwargs)
        root, self.content, self.top_bar = child_page("History")
        self.add_widget(root)
        self.scroll = self.content.parent
        self.month: tuple[int, int] | None = None
        self.selected: str | None = None
        self._person = ""

    def refresh(self) -> None:
        app = App.get_running_app()
        today = date.fromisoformat(app.today())
        if self._person != app.active_user_id or self.month is None:
            self._person, self.month, self.selected = app.active_user_id, (today.year, today.month), None
        summary = self.summary()
        if summary is None:
            rebuild(self.content, [load_error()])
            return
        prefix = "{:04d}-{:02d}-".format(*self.month)
        in_month = [workout for workout in summary.history if workout["training_date"].startswith(prefix)]
        shown = [workout for workout in in_month if self.selected in (None, workout["training_date"])]
        heading = stats.day_name(self.selected, app.today()) if self.selected else "Workouts"
        sets = [item for workout in in_month for item in workout["sets"]]
        rebuild(self.content, [
            self._calendar(in_month, today),
            tile_grid([StatTile(str(len(in_month)), "WORKOUTS"), StatTile(str(len(sets)), "SETS"),
                       StatTile(*stats.volume_tile(stats.volume(sets)))], cols=3),
            section(heading),
            *(workout_card(workout, short=not self.selected) for workout in shown),
            *([] if shown else [self._empty(app)]),
        ])

    def _empty(self, app) -> Panel:
        day = self.selected
        if not day:
            return empty_state("calendar", "No workouts this month")
        log = app.manager.get_screen(routes.LOG)
        return empty_state("calendar", "No workout on this day", "",
                           QuestButton("Log a workout", primary=True, icon="add", on_release=lambda: log.begin(day)))

    def _calendar(self, workouts: list, today: date) -> Panel:
        year, month = self.month
        self.previous = IconButton("chevron_left", lambda: self.move_month(-1), fill=theme.SURFACE_VARIANT, size=40)
        self.next = IconButton("chevron_right", lambda: self.move_month(1), fill=theme.SURFACE_VARIANT, size=40)
        self.next.disabled = (year, month) >= (today.year, today.month)
        self.next.opacity = 0.35 if self.next.disabled else 1
        count: dict[str, int] = {}
        for workout in workouts:
            count[workout["training_date"]] = count.get(workout["training_date"], 0) + 1
        grid = GridLayout(cols=7, size_hint_y=None, height=0, spacing=dp(4))
        grid.bind(minimum_height=grid.setter("height"))
        for name in "MTWTFSS":
            grid.add_widget(caption(name, halign="center"))
        self.days: dict[str, CalendarDay] = {}
        for _ in range(date(year, month, 1).weekday()):
            grid.add_widget(Widget(size_hint_y=None, height=dp(42)))
        for number in range(1, calendar.monthrange(year, month)[1] + 1):
            day = date(year, month, number)
            key = day.isoformat()
            self.days[key] = CalendarDay(day, count.get(key, 0), today, key == self.selected,
                                         lambda key=key: self.choose_day(key))
            grid.add_widget(self.days[key])
        name = title(f"{calendar.month_name[month]} {year}", halign="center")
        return Panel(row(self.previous, name, self.next), grid, padding=dp(12))

    def move_month(self, step: int) -> None:
        year, month = self.month
        number = year * 12 + month - 1 + step
        self.month, self.selected = (number // 12, number % 12 + 1), None
        self.refresh()

    def choose_day(self, day: str) -> None:
        """Show one day. A second tap shows the month again."""
        self.selected = None if day == self.selected else day
        self.refresh()


class WorkoutScreen(AppScreen):
    """One finished workout with every set."""

    def __init__(self, **kwargs):
        super().__init__(name=routes.WORKOUT, **kwargs)
        root, self.content, self.top_bar = child_page("Workout", subtitle="")
        self.add_widget(root)
        self.workout_id = ""

    def show(self, argument: str) -> None:
        self.workout_id = argument

    def refresh(self) -> None:
        app = App.get_running_app()
        self.content.parent.scroll_y = 1
        summary = self.summary()
        if summary is None:
            rebuild(self.content, [load_error()])
            return
        found = [index for index, item in enumerate(summary.history) if item["workout_id"] == self.workout_id]
        if not found:  # It was edited or deleted from another tab.
            self.top_bar.title_label.text, self.top_bar.subtitle_label.text = "Workout", ""
            rebuild(self.content, [empty_state("history", "This workout is no longer here")])
            return
        workout = self.workout = summary.history[found[0]]
        records = {item["exercise_id"]: item
                   for item in stats.new_records(summary.history[found[0] + 1:], workout["sets"])}
        self.top_bar.title_label.text = stats.workout_title(workout)
        self.top_bar.subtitle_label.text = stats.day_name(workout["training_date"], app.today())
        volume = stats.volume(workout["sets"])
        log = app.manager.get_screen(routes.LOG)
        self.again_button = QuestButton("Do it again", primary=True, icon="play",
                                        on_release=lambda: log.begin(app.today(), workout=workout))
        self.edit_button = QuestButton("Edit", icon="edit", on_release=lambda: log.begin(
            workout["training_date"], workout=workout, edit=True))
        self.delete_button = QuestButton("Delete", icon="delete", danger=True, on_release=self.delete)
        rebuild(self.content, [
            tile_grid([
                StatTile(str(len(workout["sets"])), "SETS"),
                StatTile(*(stats.volume_tile(volume) if volume else (str(sum(s["reps"] for s in workout["sets"])), "REPS"))),
                StatTile(f"+{len(workout['sets']) * XP_PER_SET}", "XP", color=theme.PROGRESSION),
            ], cols=3),
            *(self._exercise_card(exercise_id, sets, records.get(exercise_id))
              for exercise_id, sets in stats.by_exercise(workout["sets"]).items()),
            self.again_button,
            row(self.edit_button, self.delete_button, spacing=10),
        ])

    @staticmethod
    def _exercise_card(exercise_id: str, sets: list, record: dict | None) -> Card:
        app = App.get_running_app()
        heading = row(title(stats.exercise_name(exercise_id)), spacing=8)
        if record:
            heading.add_widget(Badge("Record", theme.WARNING, icon="trophy", pos_hint={"center_y": 0.5}))
        lines = [row(label(f"Set {number}", theme.TEXT_SECONDARY), label(stats.set_text(item), theme.TEXT_PRIMARY,
                                                                         halign="right"))
                 for number, item in enumerate(sets, start=1)]
        return Card(heading, column(*lines, spacing=4),
                    on_release=lambda: app.open_screen(routes.EXERCISE, exercise_id))

    def delete(self):
        app = App.get_running_app()

        def action() -> None:
            try:
                with app.open_data():
                    store.delete_workout(app.active_user_id, self.workout_id)
            except Exception:
                Logger.exception("History: the workout could not be deleted")
                self.content.add_widget(label(DELETE_ERROR, theme.WARNING))
                return
            app.go_back()

        return confirm("Delete this workout?", f"Its {count_text(len(self.workout['sets']), 'set')} and its XP are "
                       "removed from your progress.", "Delete workout", action)

