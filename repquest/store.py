"""The app's own data beside the team tables: people, settings, the unfinished workout and body weight. Shared file.

The people are rows of Mehmet Arif's ``profiles`` table. Two more tables are added here: ``app_state`` for small values
and ``body_weights``. The functions open the database with ``db.connect()``, like the team features. No Kivy.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import closing
from datetime import date
from pathlib import Path

from repquest import db

TABLES = {
    "app_state": """
        CREATE TABLE IF NOT EXISTS app_state (
            key   TEXT NOT NULL PRIMARY KEY,
            value TEXT NOT NULL
        )""",
    "body_weights": """
        CREATE TABLE IF NOT EXISTS body_weights (
            user_id   TEXT NOT NULL REFERENCES profiles (user_id),
            day       TEXT NOT NULL CHECK (day IS date(day)),
            weight_kg REAL NOT NULL CHECK (typeof(weight_kg) = 'real' AND weight_kg BETWEEN 20 AND 400),
            PRIMARY KEY (user_id, day)
        )""",
}

MAX_NAME_LENGTH = 24
ACTIVE_USER = "active_user"
# The starting data of the database screen has two test profiles. They are not people who use the app.
_PEOPLE = "user_id NOT LIKE 'demo\\_%' ESCAPE '\\'"

DEFAULT_SETTINGS = {
    "weekly_goal": 3,
    "rest_seconds": 90,
    "skin": "light",
    "hair_color": "brown",
    "hair_style": "short",
    "next_plan_day": 1,
}


def create_tables(conn: sqlite3.Connection) -> None:
    for statement in TABLES.values():
        conn.execute(statement)


# Small values -------------------------------------------------------------------------------------------------------


def _read(conn: sqlite3.Connection, key: str) -> object:
    row = conn.execute("SELECT value FROM app_state WHERE key = ?", (key,)).fetchone()
    return json.loads(row["value"]) if row else None


def _write(conn: sqlite3.Connection, key: str, value: object) -> None:
    conn.execute("INSERT INTO app_state (key, value) VALUES (?, ?) "
                 "ON CONFLICT (key) DO UPDATE SET value = excluded.value", (key, json.dumps(value)))


def settings(user_id: str) -> dict:
    """The settings and the look of ``user_id``, with the default for everything not chosen yet."""
    with closing(db.connect()) as conn:
        return {**DEFAULT_SETTINGS, **(_read(conn, f"settings:{user_id}") or {})}


def save_settings(user_id: str, **changes) -> dict:
    """Change some settings and return all of them."""
    unknown = set(changes) - set(DEFAULT_SETTINGS)
    if unknown:
        raise ValueError(f"unknown settings: {sorted(unknown)}")
    with closing(db.connect()) as conn, conn:
        saved = {**(_read(conn, f"settings:{user_id}") or {}), **changes}
        _write(conn, f"settings:{user_id}", saved)
    return {**DEFAULT_SETTINGS, **saved}


def load_draft(user_id: str) -> dict | None:
    """The workout that ``user_id`` started and has not finished, or None."""
    with closing(db.connect()) as conn:
        return _read(conn, f"draft:{user_id}")


def save_draft(user_id: str, draft: dict | None) -> None:
    """Keep the unfinished workout, so closing the app loses nothing. None removes it."""
    with closing(db.connect()) as conn, conn:
        if draft is None:
            conn.execute("DELETE FROM app_state WHERE key = ?", (f"draft:{user_id}",))
        else:
            _write(conn, f"draft:{user_id}", draft)


# People -------------------------------------------------------------------------------------------------------------


def clean_name(name: str) -> str:
    """The name without extra spaces. Raise ``ValueError`` when it cannot be used."""
    cleaned = " ".join(name.split())
    if not cleaned:
        raise ValueError("Enter a name")
    if len(cleaned) > MAX_NAME_LENGTH:
        raise ValueError(f"Use {MAX_NAME_LENGTH} letters or fewer")
    return cleaned


def people() -> list[dict]:
    """Everybody who uses the app on this phone, as dicts with ``user_id`` and ``display_name``, oldest first."""
    with closing(db.connect()) as conn:
        rows = conn.execute(f"SELECT user_id, display_name FROM profiles WHERE {_PEOPLE} ORDER BY rowid").fetchall()
    return [dict(row) for row in rows]


def _check_free(conn: sqlite3.Connection, name: str, user_id: str = "") -> None:
    for row in conn.execute(f"SELECT user_id, display_name FROM profiles WHERE {_PEOPLE}"):
        if row["user_id"] != user_id and row["display_name"].casefold() == name.casefold():
            raise ValueError("This name is already used")


def create_person(name: str) -> str:
    """Add a person, make them the active one and return the new ``user_id``."""
    name, user_id = clean_name(name), f"user_{uuid.uuid4().hex[:12]}"
    with closing(db.connect()) as conn, conn:
        _check_free(conn, name)
        conn.execute("INSERT INTO profiles (user_id, display_name) VALUES (?, ?)", (user_id, name))
        _write(conn, ACTIVE_USER, user_id)
    return user_id


def rename_person(user_id: str, name: str) -> None:
    name = clean_name(name)
    with closing(db.connect()) as conn, conn:
        _check_free(conn, name, user_id)
        conn.execute("UPDATE profiles SET display_name = ? WHERE user_id = ?", (name, user_id))


def set_active_person(user_id: str) -> None:
    with closing(db.connect()) as conn, conn:
        _write(conn, ACTIVE_USER, user_id)


def active_person(path: Path | str) -> dict | None:
    """The person who used the app last, or None before the first start is finished. It only reads."""
    with closing(db.connect(path)) as conn:
        if not {"app_state", "profiles"} <= set(db.table_names(conn)):
            return None
        rows = conn.execute(f"SELECT user_id, display_name FROM profiles WHERE {_PEOPLE} ORDER BY rowid").fetchall()
        active = _read(conn, ACTIVE_USER)
    return next((dict(row) for row in rows if row["user_id"] == active), dict(rows[0]) if rows else None)


def delete_person(user_id: str) -> None:
    """Delete a person with everything that belongs to them, all or nothing."""
    with closing(db.connect()) as conn, conn:
        for table in ("xp_awards", "workout_sets"):
            conn.execute(f"DELETE FROM {table} WHERE workout_id IN (SELECT workout_id FROM workouts WHERE user_id = ?)",
                         (user_id,))
        for table in ("workouts", "plan_exercises", "fitness_levels", "body_weights"):
            conn.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM friendships WHERE ? IN (requester_id, addressee_id)", (user_id,))
        conn.execute("DELETE FROM app_state WHERE key IN (?, ?)", (f"settings:{user_id}", f"draft:{user_id}"))
        conn.execute("DELETE FROM profiles WHERE user_id = ?", (user_id,))


# Workouts and body weight -------------------------------------------------------------------------------------------


def delete_workout(user_id: str, workout_id: str) -> None:
    """Delete a finished workout with its sets and its XP."""
    with closing(db.connect()) as conn, conn:
        if conn.execute("SELECT 1 FROM workouts WHERE workout_id = ? AND user_id = ?",
                        (workout_id, user_id)).fetchone() is None:
            raise ValueError(f"{user_id} has no workout {workout_id}")
        for table in ("xp_awards", "workout_sets", "workouts"):
            conn.execute(f"DELETE FROM {table} WHERE workout_id = ?", (workout_id,))


def save_body_weight(user_id: str, day: str, weight_kg: float) -> None:
    """Save the body weight of one day. A second value for the same day replaces the first."""
    date.fromisoformat(day)
    if not 20 <= weight_kg <= 400:
        raise ValueError("Enter a weight between 20 and 400 kg")
    with closing(db.connect()) as conn, conn:
        conn.execute("INSERT INTO body_weights (user_id, day, weight_kg) VALUES (?, ?, ?) "
                     "ON CONFLICT (user_id, day) DO UPDATE SET weight_kg = excluded.weight_kg",
                     (user_id, day, float(weight_kg)))


def body_weights(user_id: str) -> list[tuple[str, float]]:
    """The saved body weights as (day, kg), oldest first."""
    with closing(db.connect()) as conn:
        rows = conn.execute("SELECT day, weight_kg FROM body_weights WHERE user_id = ? ORDER BY day", (user_id,))
        return [(row["day"], row["weight_kg"]) for row in rows]
