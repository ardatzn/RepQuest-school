"""XP, game level and avatar progression. Owner: Duru Göktaş.

Expected behavior and the acceptance example: see README.md in this folder.

Rules from the shared contract:
- XP is awarded per completed ``workout_id``. The same ``workout_id`` never gives XP twice.
- Each XP award keeps the date it was earned, so the weekly leaderboard can sum XP for one week.
- The game level comes only from XP. It is separate from the fitness level of the level test.

Like the other features, the functions open the database with ``db.connect()``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from contextlib import closing
from dataclasses import dataclass
from math import sqrt

from repquest import db, stats
from repquest.character import Outfit
from repquest.contracts import MUSCLE_GROUPS
from team.ferhat.exercise_library import exercise_by_id

XP_PER_SET = 10
SECONDARY_MUSCLE_XP = 5  # A set also gives this to each muscle that only helps.
FIRST_LEVEL_XP = 100
MORE_XP_PER_LEVEL = 50  # Every level needs this much more XP than the one before it.
FULL_GROWTH_XP = 4000  # The muscle XP at which a muscle group of the character stops growing.


# XP ----------------------------------------------------------------------------------------------------------------


def award_workout_xp(user_id: str, workout_id: str) -> int:
    """Award XP for a completed workout and return the XP added (0 when it was already awarded).

    Every completed set gives ``XP_PER_SET``. The XP is earned on the training day of the workout.
    """
    with closing(db.connect()) as conn, conn:
        workout = conn.execute(
            """SELECT training_date, COUNT(workout_sets.set_number) AS set_count
               FROM workouts LEFT JOIN workout_sets USING (workout_id)
               WHERE workout_id = ? AND user_id = ? GROUP BY workout_id""",
            (workout_id, user_id),
        ).fetchone()
        if workout is None:
            raise ValueError(f"{user_id} has no finished workout {workout_id}")
        xp = workout["set_count"] * XP_PER_SET
        added = conn.execute(
            "INSERT INTO xp_awards (workout_id, xp, earned_date) VALUES (?, ?, ?) ON CONFLICT (workout_id) DO NOTHING",
            (workout_id, xp, workout["training_date"]),
        ).rowcount
    return xp if added else 0


def total_xp(user_id: str) -> int:
    """All XP that ``user_id`` has earned."""
    with closing(db.connect()) as conn:
        return conn.execute(
            "SELECT COALESCE(SUM(xp), 0) FROM xp_awards JOIN workouts USING (workout_id) WHERE user_id = ?",
            (user_id,),
        ).fetchone()[0]


# Game level --------------------------------------------------------------------------------------------------------


def xp_for_next_level(level: int) -> int:
    """The XP between game ``level`` and the next one: 100, 150, 200 and so on."""
    if level < 1:
        raise ValueError(f"game levels start at 1: {level}")
    return FIRST_LEVEL_XP + MORE_XP_PER_LEVEL * (level - 1)


def level_progress(total_xp: int) -> tuple[int, int, int]:
    """Return the game level, the XP earned in it and the XP that it needs."""
    if total_xp < 0:
        raise ValueError(f"total XP cannot be negative: {total_xp}")
    level, rest = 1, total_xp
    while rest >= xp_for_next_level(level):
        rest -= xp_for_next_level(level)
        level += 1
    return level, rest, xp_for_next_level(level)


def game_level(total_xp: int) -> int:
    """Return the game level for ``total_xp``, starting at level 1 for 0 XP."""
    return level_progress(total_xp)[0]


# Avatar ------------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class AvatarStage:
    """The clothes that the character wears from a game level on."""

    name: str
    first_level: int
    outfit: Outfit
    color: str  # The light behind the character.


_GOLD = "#EDB92E"
AVATAR_STAGES: tuple[AvatarStage, ...] = (
    AvatarStage("Rookie", 1, Outfit(("#0E1E40", "#23469A", "#3565D6", "#6B95F2")), "#3565D6"),
    AvatarStage("Athlete", 3, Outfit(("#28340A", "#86A81B", "#B5DC2C", "#DDF77E"), headband="#F5F6F8"), "#B5DC2C"),
    AvatarStage("Contender", 6, Outfit(("#451D06", "#B4551A", "#EC7A2C", "#FFA867"), headband="#F5F6F8",
                                       wristbands="#F5F6F8"), "#EC7A2C"),
    AvatarStage("Champion", 10, Outfit(("#430D12", "#A3202C", "#DB3443", "#F96F79"), headband=_GOLD,
                                       wristbands=_GOLD, belt=_GOLD), "#DB3443"),
    AvatarStage("Master", 15, Outfit(("#21124D", "#5438B8", "#7D5CF0", "#A992FF"), headband=_GOLD, wristbands=_GOLD,
                                     belt=_GOLD, cape=("#160B36", "#382280", "#4C31A8", "#6A4BD0")), "#7D5CF0"),
    AvatarStage("Legend", 20, Outfit(("#0A0B0F", "#1C1E27", "#2D303C", "#4A4F60"), shorts=("#4A3205", "#B98517",
                                     "#EDB92E", "#FFE27A"), wristbands=_GOLD, belt=_GOLD, crown=True,
                                     cape=("#430D12", "#8A1C27", "#C12C3A", "#E45360")), _GOLD),
)


def avatar_look(level: int) -> AvatarStage:
    """The avatar stage for game ``level``."""
    if level < 1:
        raise ValueError(f"game levels start at 1: {level}")
    return [stage for stage in AVATAR_STAGES if level >= stage.first_level][-1]


def avatar_stage(level: int) -> str:
    """Return the name of the avatar stage for game ``level``."""
    return avatar_look(level).name


def next_stage(level: int) -> AvatarStage | None:
    """The stage after the one of game ``level``, or None for the last one."""
    return next((stage for stage in AVATAR_STAGES if stage.first_level > level), None)


# Muscles -----------------------------------------------------------------------------------------------------------


def muscle_xp(history: Iterable[dict]) -> dict[str, int]:
    """The XP of every muscle group, from all sets in ``history``."""
    result = dict.fromkeys(MUSCLE_GROUPS, 0)
    for workout in history:
        for item in workout["sets"]:
            exercise = exercise_by_id(item["exercise_id"])
            if exercise is None:
                continue
            result[exercise.primary_muscle] += XP_PER_SET
            for muscle in exercise.secondary_muscles:
                result[muscle] += SECONDARY_MUSCLE_XP
    return result


def growth(xp: int) -> float:
    """How much a muscle group of the character has grown, from 0 to 1. The first workouts show the most."""
    return min(1.0, sqrt(xp / FULL_GROWTH_XP))


# Achievements ------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Achievement:
    """``measure`` turns the history into the number that must reach ``target``."""

    key: str
    name: str
    goal: str
    icon: str
    target: int
    measure: Callable[[list], float]


def _heaviest(history: list) -> float:
    return max((item["weight_kg"] for workout in history for item in workout["sets"]), default=0)


def _weeks_with_three_days(history: list) -> int:
    days: dict = {}
    for day in stats.training_days(history):
        monday = stats.monday_of(day)
        days[monday] = days.get(monday, 0) + 1
    return sum(count >= 3 for count in days.values())


def _most_muscles_in_a_week(history: list) -> int:
    found: dict = {}
    for workout in history:
        muscles = found.setdefault(stats.monday_of(workout["training_date"]), set())
        muscles.update(e.primary_muscle for e in map(exercise_by_id, stats.by_exercise(workout["sets"])) if e)
    return max(map(len, found.values()), default=0)


def _total_volume(history: list) -> float:
    return sum(stats.volume(workout["sets"]) for workout in history)


ACHIEVEMENTS: tuple[Achievement, ...] = (
    Achievement("first_workout", "First step", "Finish your first workout", "flag", 1, len),
    Achievement("workouts_10", "Regular", "Finish 10 workouts", "dumbbell", 10, len),
    Achievement("workouts_50", "Dedicated", "Finish 50 workouts", "dumbbell", 50, len),
    Achievement("workouts_100", "Iron habit", "Finish 100 workouts", "dumbbell", 100, len),
    Achievement("streak_3", "On fire", "Train 3 days in a row", "fire", 3, stats.best_streak),
    Achievement("streak_7", "Unstoppable", "Train 7 days in a row", "fire", 7, stats.best_streak),
    Achievement("weeks_4", "Steady month", "Train 3 days a week in 4 weeks", "calendar", 4, _weeks_with_three_days),
    Achievement("all_muscles", "Whole body", "Train all 6 muscle groups in one week", "person", 6,
                _most_muscles_in_a_week),
    Achievement("records_5", "Record breaker", "Beat your best set 5 times", "trophy", 5, stats.record_count),
    Achievement("records_25", "New heights", "Beat your best set 25 times", "trophy", 25, stats.record_count),
    Achievement("weight_100", "Three digits", "Lift 100 kg in one set", "weight", 100, _heaviest),
    Achievement("volume_10t", "Ten tonnes", "Lift 10,000 kg in total", "up", 10_000, _total_volume),
    Achievement("volume_100t", "Hundred tonnes", "Lift 100,000 kg in total", "up", 100_000, _total_volume),
)


def achievements(history: Iterable[dict]) -> list[tuple[Achievement, float]]:
    """Every achievement with the number reached so far. It is earned when the number is at least ``target``."""
    workouts = list(history)
    return [(item, item.measure(workouts)) for item in ACHIEVEMENTS]


def earned(history: Iterable[dict]) -> set[str]:
    """The keys of the achievements that ``history`` has earned."""
    return {item.key for item, value in achievements(history) if value >= item.target}
