"""Exercise library, search and filtering. Owner: Ferhat Altunel.

Expected behavior and the acceptance example: see README.md in this folder.

Rules from the shared contract:
- Every exercise has a permanent ``exercise_id`` matching ``repquest.contracts.EXERCISE_ID_PATTERN``.
- Muscle group filters use the ids in ``repquest.contracts.MUSCLE_GROUPS``.
- The Workout A exercises in ``repquest.demo_data.WORKOUT_A_EXERCISES`` keep their ids: ``bench_press``, ``dumbbell_row``,
  ``squat``.

The first 30 exercises have the ids, names and muscle groups of the original RepQuest Android app. The last five are from
Ferhat's pull request 6.
"""

from __future__ import annotations

import sqlite3

from repquest.contracts import MUSCLE_GROUPS, Exercise
from repquest.demo_data import WORKOUT_A_EXERCISES

# Workout A first and unchanged, then the rest of each muscle group. New exercises go to the end: the plans use the order
# of the database, where an update adds them after the ones that are already there. Never remove or rename an id, because
# saved plans and workouts refer to it.
LIBRARY: tuple[Exercise, ...] = (
    *WORKOUT_A_EXERCISES,
    Exercise("push_up", "Push-Up", "chest", ("shoulders", "arms")),
    Exercise("incline_dumbbell_press", "Incline Dumbbell Press", "chest", ("shoulders", "arms")),
    Exercise("chest_fly", "Chest Fly", "chest"),
    Exercise("machine_chest_press", "Machine Chest Press", "chest", ("arms", "shoulders")),
    Exercise("lat_pulldown", "Lat Pulldown", "back", ("arms",)),
    Exercise("pull_up", "Pull-Up", "back", ("arms",)),
    Exercise("barbell_row", "Barbell Row", "back", ("arms", "core")),
    Exercise("seated_cable_row", "Seated Cable Row", "back", ("arms",)),
    Exercise("walking_lunge", "Walking Lunge", "legs", ("core",)),
    Exercise("leg_press", "Leg Press", "legs"),
    Exercise("romanian_deadlift", "Romanian Deadlift", "legs", ("back",)),
    Exercise("calf_raise", "Calf Raise", "legs"),
    Exercise("overhead_press", "Overhead Press", "shoulders", ("arms",)),
    Exercise("lateral_raise", "Lateral Raise", "shoulders"),
    Exercise("face_pull", "Face Pull", "shoulders", ("back",)),
    Exercise("front_raise", "Front Raise", "shoulders"),
    Exercise("rear_delt_fly", "Rear Delt Fly", "shoulders", ("back",)),
    Exercise("biceps_curl", "Biceps Curl", "arms"),
    Exercise("triceps_pushdown", "Triceps Pushdown", "arms"),
    Exercise("hammer_curl", "Hammer Curl", "arms"),
    Exercise("overhead_triceps_extension", "Overhead Triceps Extension", "arms"),
    Exercise("preacher_curl", "Preacher Curl", "arms"),
    Exercise("cable_crunch", "Cable Crunch", "core"),
    Exercise("hanging_leg_raise", "Hanging Leg Raise", "core"),
    Exercise("weighted_sit_up", "Weighted Sit-Up", "core"),
    Exercise("woodchop", "Woodchop", "core"),
    Exercise("ab_wheel_rollout", "Ab Wheel Rollout", "core"),
    Exercise("lunge", "Lunge", "legs", ("core",)),
    Exercise("shoulder_press", "Shoulder Press", "shoulders", ("arms",)),
    Exercise("triceps_dip", "Triceps Dip", "arms", ("chest", "shoulders")),
    Exercise("plank", "Plank", "core", ("shoulders",)),
    Exercise("crunch", "Crunch", "core"),
)

_BY_ID = {exercise.exercise_id: exercise for exercise in LIBRARY}


def all_exercises() -> list:
    """Return every library exercise as ``repquest.contracts.Exercise`` values."""
    return list(LIBRARY)


def exercise_by_id(exercise_id: str) -> Exercise | None:
    """The library exercise with ``exercise_id``, or None."""
    return _BY_ID.get(exercise_id)


def search_exercises(query: str = "", muscle_group: str | None = None) -> list:
    """Return exercises whose name contains ``query`` (case-insensitive), optionally only one muscle group.

    The filter uses the main muscle, so the Back filter does not show an exercise that only also trains the back.
    """
    if muscle_group is not None and muscle_group not in MUSCLE_GROUPS:
        raise ValueError(f"unknown muscle group: {muscle_group!r}")
    text = query.strip().casefold()
    return [
        exercise
        for exercise in LIBRARY
        if text in exercise.name.casefold() and muscle_group in (None, exercise.primary_muscle)
    ]


def add_to_database(conn: sqlite3.Connection) -> None:
    """Add the library to the shared exercise tables if it is missing. Rows that exist are never changed.

    Plans and workout sets may only refer to exercises in these tables. Call it inside ``with conn:``.
    """
    conn.executemany(
        "INSERT INTO exercises (exercise_id, name, primary_muscle) VALUES (?, ?, ?) "
        "ON CONFLICT (exercise_id) DO NOTHING",
        [(e.exercise_id, e.name, e.primary_muscle) for e in LIBRARY],
    )
    conn.executemany(
        "INSERT INTO exercise_secondary_muscles (exercise_id, muscle) VALUES (?, ?) "
        "ON CONFLICT (exercise_id, muscle) DO NOTHING",
        [(e.exercise_id, muscle) for e in LIBRARY for muscle in e.secondary_muscles],
    )
