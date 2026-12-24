"""Workout and set logging, history and streak. Owner: Judith Ilunga."""

from __future__ import annotations

import sqlite3
import uuid
from contextlib import closing
from datetime import date, timedelta

from repquest import db as shared_db
from repquest.contracts import is_valid_exercise_id

# None uses the shared database of the app. A test can set a file path to use its own small database.
DB_PATH = None


def _connect() -> sqlite3.Connection:
    if DB_PATH is None:
        return shared_db.connect()
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute(
        "CREATE TABLE IF NOT EXISTS workouts ("
        "workout_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, "
        "template_id TEXT, training_date TEXT NOT NULL)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS workout_sets ("
        "workout_id TEXT NOT NULL, set_number INTEGER NOT NULL, exercise_id TEXT NOT NULL, "
        "weight_kg REAL NOT NULL, reps INTEGER NOT NULL)"
    )
    return db


def finish_workout(user_id: str, template_id: str | None, sets: list, training_date: str) -> str:
    """Save a completed workout with its sets and return its new `workout_id`.

    Each set is a dict: {"exercise_id": "bench_press", "weight_kg": 40, "reps": 8}.
    """
    if not sets:
        raise ValueError("a workout needs at least one set")
    for s in sets:
        if not is_valid_exercise_id(s["exercise_id"]):
            raise ValueError("invalid exercise_id")
        if s["weight_kg"] < 0 or s["reps"] < 1:
            raise ValueError("invalid weight or reps")
    date.fromisoformat(training_date)  # rejects a badly written date

    workout_id = uuid.uuid4().hex
    with closing(_connect()) as db, db:  # saves everything, or nothing
        db.execute(
            "INSERT INTO workouts (workout_id, user_id, template_id, training_date) VALUES (?, ?, ?, ?)",
            (workout_id, user_id, template_id, training_date),
        )
        db.executemany(
            "INSERT INTO workout_sets (workout_id, set_number, exercise_id, weight_kg, reps) VALUES (?, ?, ?, ?, ?)",
            [(workout_id, number, s["exercise_id"], s["weight_kg"], s["reps"]) for number, s in enumerate(sets, start=1)],
        )
    return workout_id


def workout_history(user_id: str) -> list:
    """Return the completed workouts of `user_id`, newest first."""
    with closing(_connect()) as db:
        rows = db.execute(
            "SELECT * FROM workouts WHERE user_id = ? "
            "ORDER BY training_date DESC, rowid DESC",
            (user_id,),
        ).fetchall()
        history = []
        for row in rows:
            workout = dict(row)
            workout["sets"] = [
                dict(s)
                for s in db.execute(
                    "SELECT exercise_id, weight_kg, reps FROM workout_sets "
                    "WHERE workout_id = ? ORDER BY rowid",
                    (row["workout_id"],),
                )
            ]
            workout["set_count"] = len(workout["sets"])  # The team flow reads this.
            history.append(workout)
    return history


def current_streak(user_id: str, today: str) -> int:
    """Return the number of consecutive training days up to `today`. Each date counts once."""
    days = {w["training_date"] for w in workout_history(user_id)}
    day = date.fromisoformat(today)
    # No workout yet today: yesterday's streak still counts
    if day.isoformat() not in days:
        day -= timedelta(days=1)
    streak = 0
    while day.isoformat() in days:
        streak += 1
        day -= timedelta(days=1)
    return streak
