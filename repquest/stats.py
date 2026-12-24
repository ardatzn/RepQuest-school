"""Numbers for the charts, records and calendar, calculated from the workout history. Shared file. No Kivy.

``history`` is always the result of Judith's ``workout_history``: the newest workout first, each with its ``sets``.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from repquest.contracts import MUSCLE_GROUPS, Exercise
from team.ferhat.exercise_library import all_exercises, exercise_by_id


def day_name(day: str, today: str) -> str:
    """``Today``, ``Yesterday`` or a date such as ``Mon 21 Dec``, with the year when it is another one."""
    value, now = date.fromisoformat(day), date.fromisoformat(today)
    if value == now:
        return "Today"
    if value == now - timedelta(days=1):
        return "Yesterday"
    return f"{value:%a} {value.day} {value:%b}" + ("" if value.year == now.year else f" {value.year}")


def monday_of(day: str | date) -> date:
    value = date.fromisoformat(day) if isinstance(day, str) else day
    return value - timedelta(days=value.weekday())


def kg_text(value: float) -> str:
    """``62.5`` or ``60``: a weight without useless zeros."""
    return f"{round(value, 2):g}"


def volume_tile(kg: float) -> tuple[str, str]:
    """The lifted weight as a number and its meaning, for a small tile."""
    return (f"{kg:,.0f}", "KG LIFTED") if kg < 10_000 else (f"{kg / 1000:,.1f}", "TONNES LIFTED")


def volume_text(kg: float) -> str:
    """``850 kg`` or ``12.4 t``."""
    return f"{kg:,.0f} kg" if kg < 10_000 else f"{kg / 1000:,.1f} t"


def set_text(item: dict) -> str:
    """``40 kg × 8``, or ``12 reps`` for a set with body weight only."""
    if item["weight_kg"]:
        return f"{kg_text(item['weight_kg'])} kg × {item['reps']}"
    return f"{item['reps']} rep" + ("" if item["reps"] == 1 else "s")


# One workout --------------------------------------------------------------------------------------------------------


def volume(sets: Iterable[dict]) -> float:
    """The lifted weight: weight times reps, for all sets."""
    return sum(item["weight_kg"] * item["reps"] for item in sets)


def by_exercise(sets: Iterable[dict]) -> dict[str, list[dict]]:
    """The sets of every exercise, in the order in which the exercises were done."""
    groups: dict[str, list[dict]] = {}
    for item in sets:
        groups.setdefault(item["exercise_id"], []).append(item)
    return groups


def exercise_name(exercise_id: str) -> str:
    exercise = exercise_by_id(exercise_id)
    return exercise.name if exercise else exercise_id


def muscle_title(exercise_ids: Iterable[str]) -> str:
    """A name for a workout from its main muscles: ``Chest & Back``, or ``Full body`` for five or more groups."""
    found = Counter(exercise.primary_muscle for exercise in map(exercise_by_id, exercise_ids) if exercise)
    if not found:
        return "Workout"
    if len(found) >= 5:
        return "Full body"
    names = [MUSCLE_GROUPS[muscle] for muscle, _ in found.most_common()]
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} & {names[-1]}"


def workout_title(workout: dict) -> str:
    return muscle_title(item["exercise_id"] for item in workout["sets"])


# Records -----------------------------------------------------------------------------------------------------------


def strength_key(item: dict) -> tuple[float, int]:
    """Sets compare by weight and then by reps."""
    return (item["weight_kg"], item["reps"])


def best_sets(history: Iterable[dict]) -> dict[str, dict]:
    """The best set of every exercise, with the day it was done as ``training_date``."""
    best: dict[str, dict] = {}
    for workout in reversed(list(history)):  # Oldest first, so a record keeps the day it was first reached.
        for item in workout["sets"]:
            old = best.get(item["exercise_id"])
            if old is None or strength_key(item) > strength_key(old):
                best[item["exercise_id"]] = {**item, "training_date": workout["training_date"]}
    return best


def new_records(earlier: Iterable[dict], sets: Iterable[dict]) -> list[dict]:
    """The best sets that beat every earlier workout. The first time of an exercise is not a record."""
    before, now = best_sets(earlier), best_sets([{"sets": list(sets), "training_date": ""}])
    return [item for exercise_id, item in now.items()
            if exercise_id in before and strength_key(item) > strength_key(before[exercise_id])]


def record_count(history: Sequence[dict]) -> int:
    """How many times a workout beat the best set of an exercise."""
    best: dict[str, tuple[float, int]] = {}
    count = 0
    for workout in reversed(history):
        for exercise_id, sets in by_exercise(workout["sets"]).items():
            top = max(map(strength_key, sets))
            if exercise_id in best and top > best[exercise_id]:
                count += 1
            best[exercise_id] = max(top, best.get(exercise_id, top))
    return count


def estimated_max(item: dict) -> float:
    """The estimated weight for one rep, with the Epley formula."""
    return item["weight_kg"] * (1 + item["reps"] / 30) if item["reps"] > 1 else item["weight_kg"]


@dataclass(frozen=True)
class Session:
    """One exercise on one training day."""

    day: str
    sets: tuple[dict, ...]

    @property
    def best(self) -> dict:
        return max(self.sets, key=strength_key)


def exercise_sessions(history: Iterable[dict], exercise_id: str) -> list[Session]:
    """Every day on which ``exercise_id`` was trained, oldest first."""
    days: dict[str, list[dict]] = {}
    for workout in reversed(list(history)):
        sets = [item for item in workout["sets"] if item["exercise_id"] == exercise_id]
        if sets:
            days.setdefault(workout["training_date"], []).extend(sets)
    return [Session(day, tuple(sets)) for day, sets in sorted(days.items())]


def last_sets(history: Iterable[dict], exercise_id: str) -> list[dict]:
    """The sets of the newest workout with ``exercise_id``, or an empty list."""
    for workout in history:
        sets = [item for item in workout["sets"] if item["exercise_id"] == exercise_id]
        if sets:
            return sets
    return []


def trained_exercises(history: Iterable[dict]) -> list[Exercise]:
    """The exercises in the history, the most often trained first and then in the order of the library."""
    count = Counter(exercise_id for workout in history for exercise_id in by_exercise(workout["sets"]))
    return sorted((exercise for exercise in all_exercises() if exercise.exercise_id in count),
                  key=lambda exercise: -count[exercise.exercise_id])


# Weeks, days and muscles -------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Week:
    monday: date
    workouts: int = 0
    sets: int = 0
    volume: float = 0


def weeks(history: Iterable[dict], today: str, count: int = 8) -> list[Week]:
    """The last ``count`` weeks up to the week of ``today``, oldest first, also the weeks without training."""
    last = monday_of(today)
    found = {last - timedelta(weeks=n): [0, 0, 0.0] for n in range(count)}
    for workout in history:
        values = found.get(monday_of(workout["training_date"]))
        if values is not None:
            values[0] += 1
            values[1] += len(workout["sets"])
            values[2] += volume(workout["sets"])
    return [Week(monday, *found[monday]) for monday in sorted(found)]


def training_days(history: Iterable[dict]) -> set[str]:
    return {workout["training_date"] for workout in history}


def best_streak(history: Iterable[dict]) -> int:
    """The longest run of training days without a break."""
    best = run = 0
    previous = None
    for day in sorted(map(date.fromisoformat, training_days(history))):
        run = run + 1 if previous == day - timedelta(days=1) else 1
        best, previous = max(best, run), day
    return best


def muscle_sets(history: Iterable[dict], since: str = "") -> dict[str, int]:
    """The number of sets for the main muscle of each exercise, from the day ``since``."""
    result = dict.fromkeys(MUSCLE_GROUPS, 0)
    for workout in history:
        if workout["training_date"] >= since:
            for item in workout["sets"]:
                exercise = exercise_by_id(item["exercise_id"])
                if exercise:
                    result[exercise.primary_muscle] += 1
    return result
