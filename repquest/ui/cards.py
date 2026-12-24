"""Cards that more than one screen shows: a finished workout, a training day of the plan and the character's level."""

from __future__ import annotations

from collections.abc import Callable

from kivy.app import App

from repquest import routes, stats, theme
from repquest.contracts import MUSCLE_GROUPS
from repquest.features import Summary
from repquest.ui.widgets import (
    Badge, Card, Icon, IconButton, Panel, QuestButton, Text, XpBar, caption, column, count_text, label, row, title,
)
from team.duru.gamification import XP_PER_SET
from team.ferhat.exercise_library import exercise_by_id


def exercise_lines(sets: list) -> list:
    """One line per exercise, such as ``3 × Squat`` with the best set at the right."""
    return [
        row(label(f"{len(items)} × {stats.exercise_name(exercise_id)}"),
            label(stats.set_text(max(items, key=stats.strength_key)), theme.TEXT_SECONDARY, halign="right",
                  size_hint_x=0.6), spacing=8)
        for exercise_id, items in stats.by_exercise(sets).items()
    ]


def workout_facts(workout: dict) -> str:
    volume = stats.volume(workout["sets"])
    return count_text(len(workout["sets"]), "set") + (f" · {stats.volume_text(volume)}" if volume else "")


def workout_card(workout: dict, short: bool = False) -> Card:
    """A finished workout. A tap opens it. The ``short`` one has the day and only the names of the exercises."""
    app = App.get_running_app()
    facts = workout_facts(workout)
    if short:
        facts = f"{stats.day_name(workout['training_date'], app.today())} · {facts}"
    return Card(
        row(column(title(stats.workout_title(workout)), label(facts, theme.TEXT_SECONDARY), spacing=0),
            Badge(f"+{len(workout['sets']) * XP_PER_SET} XP", theme.PROGRESSION, theme.PROGRESSION_SOFT), spacing=8),
        label(", ".join(map(stats.exercise_name, stats.by_exercise(workout["sets"])))) if short else
        column(*exercise_lines(workout["sets"]), spacing=3),
        on_release=lambda: app.open_screen(routes.WORKOUT, workout["workout_id"]),
    )


def plan_day_card(number: int, items: list, is_next: bool, on_edit: Callable[[], None] | None = None,
                  heading: str = "") -> Panel:
    """A training day of the plan with its Start button."""
    app = App.get_running_app()
    top = [column(caption(heading or f"DAY {number}", theme.PRIMARY if is_next else theme.TEXT_SECONDARY),
                  title(stats.muscle_title(item["exercise_id"] for item in items)), spacing=1)]
    if on_edit:
        top.append(IconButton("edit", on_edit, theme.TEXT_SECONDARY, theme.SURFACE_VARIANT, 40, 20))
    card = Panel(row(*top), column(*(label(f"{item['set_count']} × {item['name']}") for item in items), spacing=3))
    card.start_button = QuestButton(
        "Start", primary=is_next, icon="play",
        on_release=lambda: app.manager.get_screen(routes.LOG).begin(app.today(), plan_day=number))
    card.add_widget(card.start_button)
    return card


def level_texts(summary: Summary, big: bool = False) -> list:
    """The stage, the game level and the way to the next one."""
    return [
        Text(summary.stage.name, theme.HEADLINE if big else theme.TITLE, theme.TEXT_PRIMARY),
        row(Icon("bolt", 20, theme.PROGRESSION), Text(f"Level {summary.level}", theme.BUTTON, theme.TEXT_PRIMARY),
            spacing=4),
        XpBar(summary.level, summary.xp_into_level, summary.xp_for_next_level),
    ]


def muscle_badges(exercise_id: str) -> list:
    """The main muscle of an exercise, filled, and then the muscles that help."""
    exercise = exercise_by_id(exercise_id)
    return [Badge(MUSCLE_GROUPS[exercise.primary_muscle], theme.PRIMARY, theme.PRIMARY_SOFT),
            *(Badge(MUSCLE_GROUPS[muscle]) for muscle in exercise.secondary_muscles)]
