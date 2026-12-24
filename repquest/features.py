"""Connects the screens to the team features: the prepared database and one summary of a person. Shared file.

This module does not import Kivy, so it can be tested on its own.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from repquest import db, stats, store
from repquest.contracts import MUSCLE_GROUPS
from team.arda import plan_generator
from team.duru import gamification
from team.ferhat import exercise_library
from team.judith import workout_logger
from team.mehmet_arif import integration


@contextmanager
def open_data(path: Path | str) -> Iterator[None]:
    """Use the database ``path`` for every feature inside the ``with`` block, with all tables and the full library."""
    with integration.use_database(path):
        integration.prepare_database()
        with closing(db.connect()) as conn, conn:
            exercise_library.add_to_database(conn)
            store.create_tables(conn)
        yield


@dataclass(frozen=True)
class Summary:
    """Everything that the tabs show about one person."""

    history: list = field(default_factory=list)
    settings: dict = field(default_factory=lambda: dict(store.DEFAULT_SETTINGS))
    plan: list = field(default_factory=list)
    fitness_level: str | None = None
    draft: dict | None = None
    streak: int = 0
    xp: int = 0
    level: int = 1
    xp_into_level: int = 0
    xp_for_next_level: int = gamification.FIRST_LEVEL_XP
    muscle_xp: dict = field(default_factory=lambda: dict.fromkeys(MUSCLE_GROUPS, 0))

    @property
    def stage(self) -> gamification.AvatarStage:
        return gamification.avatar_look(self.level)

    @property
    def growth(self) -> dict[str, float]:
        return {muscle: gamification.growth(xp) for muscle, xp in self.muscle_xp.items()}

    def workouts_on(self, day: str) -> list:
        return [workout for workout in self.history if workout["training_date"] == day]

    def plan_days(self) -> dict[int, list]:
        """The plan as training day number → its exercises."""
        days: dict[int, list] = {}
        for item in self.plan:
            days.setdefault(item["day_number"], []).append(item)
        return days

    def next_plan_day(self) -> int | None:
        """The training day of the plan that comes next, or None without a plan."""
        days = self.plan_days()
        wanted = self.settings["next_plan_day"]
        return None if not days else wanted if wanted in days else min(days)


def read_summary(user_id: str, today: str) -> Summary:
    """The saved progress of ``user_id``. Call it inside ``open_data``."""
    history = workout_logger.workout_history(user_id)
    xp = gamification.total_xp(user_id)
    level, into, needed = gamification.level_progress(xp)
    return Summary(
        history=history,
        settings=store.settings(user_id),
        plan=plan_generator.saved_plan(user_id),
        fitness_level=plan_generator.saved_level(user_id),
        draft=store.load_draft(user_id),
        streak=workout_logger.current_streak(user_id, today),
        xp=xp, level=level, xp_into_level=into, xp_for_next_level=needed,
        muscle_xp=gamification.muscle_xp(history),
    )


@dataclass(frozen=True)
class Result:
    """What a finished workout has changed."""

    workout_id: str
    xp: int
    before: Summary
    after: Summary
    records: list
    achievements: list

    @property
    def level_up(self) -> bool:
        return self.after.level > self.before.level


def finish_workout(user_id: str, sets: list, day: str, today: str, plan_day: int | None = None,
                   replaces: str | None = None, template_id: str | None = None) -> Result:
    """Save a workout, give its XP and return what has changed. ``replaces`` is the workout that was edited.

    An edited workout becomes a new ``workout_id``. The old one is deleted after the new one is saved, so an error
    never loses the workout. Call it inside ``open_data``.
    """
    before = read_summary(user_id, today)
    workout_id, xp = integration.complete_workout(user_id, template_id, sets, day)
    if replaces:
        store.delete_workout(user_id, replaces)
    if plan_day is not None:
        last = max(before.plan_days(), default=1)
        store.save_settings(user_id, next_plan_day=plan_day + 1 if plan_day < last else 1)
    store.save_draft(user_id, None)
    after = read_summary(user_id, today)
    earlier = [workout for workout in before.history
               if workout["workout_id"] != replaces and workout["training_date"] <= day]
    new = gamification.earned(after.history) - gamification.earned(before.history)
    return Result(workout_id, xp, before, after, stats.new_records(earlier, sets),
                  [item for item in gamification.ACHIEVEMENTS if item.key in new])
