"""Exercise library, search and filtering. Owner: Ferhat Altunel."""

from __future__ import annotations

from repquest.contracts import Exercise
from repquest.demo_data import WORKOUT_A_EXERCISES

_EXERCISES: tuple[Exercise, ...] = WORKOUT_A_EXERCISES + (
    Exercise("push_up", "Push-Up", "chest", ("arms", "shoulders", "core")),
    Exercise("incline_dumbbell_press", "Incline Dumbbell Press", "chest", ("shoulders", "arms")),
    Exercise("pull_up", "Pull-Up", "back", ("arms",)),
    Exercise("lat_pulldown", "Lat Pulldown", "back", ("arms",)),
    Exercise("lunge", "Lunge", "legs", ("core",)),
    Exercise("romanian_deadlift", "Romanian Deadlift", "legs", ("back",)),
    Exercise("shoulder_press", "Shoulder Press", "shoulders", ("arms",)),
    Exercise("lateral_raise", "Lateral Raise", "shoulders"),
    Exercise("biceps_curl", "Biceps Curl", "arms"),
    Exercise("triceps_dip", "Triceps Dip", "arms", ("chest", "shoulders")),
    Exercise("plank", "Plank", "core", ("shoulders",)),
    Exercise("crunch", "Crunch", "core"),
)


def all_exercises() -> list:
    """Return every library exercise."""
    return list(_EXERCISES)


def search_exercises(query: str = "", muscle_group: str | None = None) -> list:
    """Return exercises whose name contains ``query``, optionally filtered by primary muscle group."""
    query = query.strip().casefold()
    return [e for e in _EXERCISES
            if query in e.name.casefold() and muscle_group in (None, e.primary_muscle)]
