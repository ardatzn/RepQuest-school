"""Product tables and relations. Owner: Mehmet Arif Yörük.

Expected behavior and the acceptance example: see README.md in this folder. Plain-language guide: EXPLAINED.md.

Rules from the shared contract (repquest/contracts.py):
- IDs are TEXT: ``user_id``, ``exercise_id``, ``template_id`` and ``workout_id``. A template such as ``workout_a`` is
  not a finished workout; finishing a workout creates a new ``workout_id``.
- XP awards are unique per ``workout_id`` and keep the date they were earned.
- The setup must work on an empty database and be safe to run again.

Open the database with ``repquest.db.connect``: SQLite checks foreign keys only when the connection turns them on.
The functions here do not commit. Call them inside ``with conn:``, which commits, or rolls back after an error.

Total XP, game level, avatar stage, streak and leaderboard have no table. They are calculated from these tables.
"""

# WHAT THIS FILE DOES: it creates the 11 tables of the database, sets their rules and adds the starting data.
# It has three parts: 1) TABLES = the SQL text of every table, 2) create_product_tables() = creates them,
# 3) add_starting_data() = adds the two demo people, the exercises and Workout A.
#
# This line lets us write modern type hints, such as "str | None", on older Python versions.
from __future__ import annotations

# Python's own SQLite library. We do not have to install anything for it.
import sqlite3

# The starting data is written in one shared file. We import it, so we do not write the same data twice.
from repquest.demo_data import DEMO_PROFILES, WORKOUT_A, WORKOUT_A_EXERCISES

# TABLES is a dictionary: the key is the table name and the value is the SQL command that creates the table.
# Words that are used in every table below:
#   CREATE TABLE IF NOT EXISTS = create the table only if it is missing. Saved data is never deleted.
#   TEXT / INTEGER / REAL      = text / whole number / decimal number.
#   NOT NULL                   = the value cannot be empty (NULL).
#   PRIMARY KEY                = the value that identifies a row. It cannot repeat.
#   REFERENCES                 = a foreign key: the row it points to must exist in the other table.
#   CHECK (...)                = a rule. The database refuses a row that breaks it.
#   DEFAULT                    = the value that is used when we do not give one.
#
# Parents come before the tables that refer to them. Primary keys say NOT NULL because SQLite allows NULL in a TEXT
# primary key otherwise. The typeof() checks are needed because SQLite would store text or 8.5 in an INTEGER column.
TABLES: dict[str, str] = {
    # TABLE 1, profiles: one row is one person.
    # user_id = the ID of the person, it cannot be empty text. display_name = the name we show. note = optional text.
    "profiles": """
        CREATE TABLE IF NOT EXISTS profiles (
            user_id      TEXT NOT NULL PRIMARY KEY CHECK (user_id <> ''),
            display_name TEXT NOT NULL CHECK (display_name <> ''),
            note         TEXT NOT NULL DEFAULT ''
        )""",
    # TABLE 2, exercises: one row is one exercise, for example Squat.
    # exercise_id = 1 to 64 characters: small letters, numbers and "_". GLOB finds any other character.
    # primary_muscle = the main muscle. It must be one of the six groups in the list.
    "exercises": """
        CREATE TABLE IF NOT EXISTS exercises (
            exercise_id    TEXT NOT NULL PRIMARY KEY
                           CHECK (length(exercise_id) BETWEEN 1 AND 64 AND exercise_id NOT GLOB '*[^a-z0-9_]*'),
            name           TEXT NOT NULL CHECK (name <> ''),
            primary_muscle TEXT NOT NULL
                           CHECK (primary_muscle IN ('chest', 'back', 'legs', 'shoulders', 'arms', 'core'))
        )""",
    # TABLE 3, exercise_secondary_muscles: one row is one extra muscle of an exercise.
    # One exercise can train many extra muscles, so they need their own table.
    # The key has two columns: the same exercise and muscle pair cannot be saved twice.
    "exercise_secondary_muscles": """
        CREATE TABLE IF NOT EXISTS exercise_secondary_muscles (
            exercise_id TEXT NOT NULL REFERENCES exercises (exercise_id),
            muscle      TEXT NOT NULL CHECK (muscle IN ('chest', 'back', 'legs', 'shoulders', 'arms', 'core')),
            PRIMARY KEY (exercise_id, muscle)
        )""",
    # TABLE 4, workout_templates: one row is one ready-made workout, for example Workout A. It is like a recipe.
    "workout_templates": """
        CREATE TABLE IF NOT EXISTS workout_templates (
            template_id TEXT NOT NULL PRIMARY KEY CHECK (template_id <> ''),
            name        TEXT NOT NULL CHECK (name <> '')
        )""",
    # TABLE 5, template_exercises: one row is one exercise inside a template.
    # It connects templates and exercises (many-to-many). set_count = how many sets.
    # The key is template + position, so two exercises cannot have the same place in one template.
    # position is the order of the exercise in the template, starting at 1.
    "template_exercises": """
        CREATE TABLE IF NOT EXISTS template_exercises (
            template_id TEXT NOT NULL REFERENCES workout_templates (template_id),
            position    INTEGER NOT NULL CHECK (typeof(position) = 'integer' AND position >= 1),
            exercise_id TEXT NOT NULL REFERENCES exercises (exercise_id),
            set_count   INTEGER NOT NULL CHECK (typeof(set_count) = 'integer' AND set_count >= 1),
            PRIMARY KEY (template_id, position)
        )""",
    # TABLE 6, fitness_levels: one row is the level test result of one person.
    # user_id is the primary key, so one person can have only one current level.
    # date(assessed_on) gives NULL for a wrong date such as 30 February, so the CHECK refuses it.
    # The current result of the level test, one row per profile. It is not the game level.
    "fitness_levels": """
        CREATE TABLE IF NOT EXISTS fitness_levels (
            user_id       TEXT NOT NULL PRIMARY KEY REFERENCES profiles (user_id),
            fitness_level TEXT NOT NULL CHECK (fitness_level IN ('beginner', 'intermediate', 'advanced')),
            assessed_on   TEXT NOT NULL CHECK (assessed_on IS date(assessed_on))
        )""",
    # TABLE 7, plan_exercises: one row is one exercise in the weekly plan of one person.
    # The key has three columns: person + training day + position on that day.
    # day_number is the first, second, ... training day of the week, not a weekday.
    "plan_exercises": """
        CREATE TABLE IF NOT EXISTS plan_exercises (
            user_id     TEXT NOT NULL REFERENCES profiles (user_id),
            day_number  INTEGER NOT NULL CHECK (typeof(day_number) = 'integer' AND day_number BETWEEN 1 AND 7),
            position    INTEGER NOT NULL CHECK (typeof(position) = 'integer' AND position >= 1),
            exercise_id TEXT NOT NULL REFERENCES exercises (exercise_id),
            set_count   INTEGER NOT NULL CHECK (typeof(set_count) = 'integer' AND set_count >= 1),
            PRIMARY KEY (user_id, day_number, position)
        )""",
    # TABLE 8, workouts: one row is one finished workout of one person.
    # workout_id = exactly 32 characters, only 0-9 and a-f. The code makes it with uuid, so every workout gets a new ID.
    # user_id = who did it (foreign key). template_id has no NOT NULL, so it can be empty.
    # finished_at = the exact time. The database fills it in by itself (DEFAULT).
    # Finished workouts only. template_id is NULL when the exercises were chosen freely. training_date is the local
    # day. finished_at is a UTC time, used only to order workouts of the same day.
    "workouts": """
        CREATE TABLE IF NOT EXISTS workouts (
            workout_id    TEXT NOT NULL PRIMARY KEY
                          CHECK (length(workout_id) = 32 AND workout_id NOT GLOB '*[^0-9a-f]*'),
            user_id       TEXT NOT NULL REFERENCES profiles (user_id),
            template_id   TEXT REFERENCES workout_templates (template_id),
            training_date TEXT NOT NULL CHECK (training_date IS date(training_date)),
            finished_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%f', 'now'))
                          CHECK (finished_at IS strftime('%Y-%m-%d %H:%M:%f', finished_at))
        )""",
    # TABLE 9, workout_sets: one row is one set of a workout, with its weight and reps.
    # The key is workout_id + set_number, because every workout has a set number 1.
    # Rules: the weight cannot be negative and the reps must be at least 1.
    # set_number is the order of the set in the whole workout: 1 to 9 for Workout A. 0 kg means body weight only.
    "workout_sets": """
        CREATE TABLE IF NOT EXISTS workout_sets (
            workout_id  TEXT NOT NULL REFERENCES workouts (workout_id),
            set_number  INTEGER NOT NULL CHECK (typeof(set_number) = 'integer' AND set_number >= 1),
            exercise_id TEXT NOT NULL REFERENCES exercises (exercise_id),
            weight_kg   REAL NOT NULL CHECK (typeof(weight_kg) = 'real' AND weight_kg >= 0),
            reps        INTEGER NOT NULL CHECK (typeof(reps) = 'integer' AND reps >= 1),
            PRIMARY KEY (workout_id, set_number)
        )""",
    # TABLE 10, xp_awards: one row is the XP that one workout gave.
    # THIS IS THE "XP ONLY ONCE" RULE: a primary key cannot repeat, so a second award for the same workout is refused.
    # workout_id is the primary key, so a workout can give XP only once. Its owner is found through workouts.
    "xp_awards": """
        CREATE TABLE IF NOT EXISTS xp_awards (
            workout_id  TEXT NOT NULL PRIMARY KEY REFERENCES workouts (workout_id),
            xp          INTEGER NOT NULL CHECK (typeof(xp) = 'integer' AND xp >= 1),
            earned_date TEXT NOT NULL CHECK (earned_date IS date(earned_date))
        )""",
    # TABLE 11, friendships: one row is one friend request between two people.
    # requester_id = who asked. addressee_id = who was asked. status = 'pending' (waiting) or 'accepted'.
    # requester_id <> addressee_id means that you cannot be your own friend.
    "friendships": """
        CREATE TABLE IF NOT EXISTS friendships (
            requester_id TEXT NOT NULL REFERENCES profiles (user_id),
            addressee_id TEXT NOT NULL REFERENCES profiles (user_id),
            status       TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'accepted')),
            PRIMARY KEY (requester_id, addressee_id),
            CHECK (requester_id <> addressee_id)
        )""",
}

# An extra rule for friendships. min() and max() put the two IDs in the same order every time.
# So "Deniz and Ece" and "Ece and Deniz" look the same, and UNIQUE refuses the second one.
# One row per pair of people: after A asks B, B cannot also ask A.
FRIENDSHIP_PAIR_INDEX = """
    CREATE UNIQUE INDEX IF NOT EXISTS friendships_one_per_pair
    ON friendships (min(requester_id, addressee_id), max(requester_id, addressee_id))"""


# PART 2: this function creates the tables. "conn" is the open connection to the database.
def create_product_tables(conn: sqlite3.Connection) -> None:
    """Create the product tables and their relations if they are missing."""
    # Go through the 11 SQL texts one by one and run each of them.
    for statement in TABLES.values():
        # conn.execute() sends one SQL command to the database.
        conn.execute(statement)
    # Then add the rule for friend pairs.
    conn.execute(FRIENDSHIP_PAIR_INDEX)


# PART 3: this function adds the first rows, so that a new database is not empty.
def add_starting_data(conn: sqlite3.Connection) -> None:
    """Add the demo profiles and Workout A if they are missing. Existing rows are never changed.

    ``ON CONFLICT ... DO NOTHING`` skips only rows whose key already exists. ``INSERT OR IGNORE`` would also hide rows
    that break a CHECK rule.
    """
    # executemany() runs the same INSERT command for every item in the list.
    # The "?" marks are filled with the values. We never write values into the SQL text (no SQL injection).
    # ON CONFLICT ... DO NOTHING = if the row is already there, skip it.
    # First: the two demo people, Deniz and Ece.
    conn.executemany(
        "INSERT INTO profiles (user_id, display_name, note) VALUES (?, ?, ?) ON CONFLICT (user_id) DO NOTHING",
        [(p.user_id, p.display_name, p.note) for p in DEMO_PROFILES],
    )
    # Second: the three exercises of Workout A.
    conn.executemany(
        "INSERT INTO exercises (exercise_id, name, primary_muscle) VALUES (?, ?, ?) "
        "ON CONFLICT (exercise_id) DO NOTHING",
        [(e.exercise_id, e.name, e.primary_muscle) for e in WORKOUT_A_EXERCISES],
    )
    # Third: the extra muscles. The two "for" words make one row for each exercise and each of its extra muscles.
    conn.executemany(
        "INSERT INTO exercise_secondary_muscles (exercise_id, muscle) VALUES (?, ?) "
        "ON CONFLICT (exercise_id, muscle) DO NOTHING",
        [(e.exercise_id, muscle) for e in WORKOUT_A_EXERCISES for muscle in e.secondary_muscles],
    )
    # Fourth: the template "Workout A". It is only one row, so we use execute() and not executemany().
    conn.execute(
        "INSERT INTO workout_templates (template_id, name) VALUES (?, ?) ON CONFLICT (template_id) DO NOTHING",
        (WORKOUT_A.template_id, WORKOUT_A.name),
    )
    # Fifth: which exercises are in Workout A, in which order and with how many sets.
    conn.executemany(
        "INSERT INTO template_exercises (template_id, position, exercise_id, set_count) VALUES (?, ?, ?, ?) "
        "ON CONFLICT (template_id, position) DO NOTHING",
        [
            (WORKOUT_A.template_id, position, item.exercise_id, item.set_count)
            # enumerate(..., start=1) counts the exercises: 1, 2, 3. This number is the position.
            for position, item in enumerate(WORKOUT_A.exercises, start=1)
        ],
    )
