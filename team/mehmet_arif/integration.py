"""Connects the team features into one flow. Owner: Mehmet Arif Yörük.

Level test -> plan -> finished workout -> history -> XP -> friends -> weekly leaderboard.

Each step calls the owner's function when it is ready. Until then it calls the stand-in from ``temporary_features.py``.
Features without a stand-in are only reported as "not ready". Errors of a ready function are never hidden.
"""

# WHAT THIS FILE DOES: it connects the work of all six team members into one flow.
# It has three parts: 1) choose the real function or the temporary one, 2) choose and prepare the database,
# 3) run the steps of the flow. The app calls this file through repquest/features.py.
#
# This line lets us write modern type hints on older Python versions.
from __future__ import annotations

# Python's own tools:
# importlib = opens a module by its name. os = reads and writes settings of the program. tempfile = temporary folders.
import importlib
import os
import tempfile
# These two are only for type hints: Callable = a function, Iterator = something that gives values step by step.
from collections.abc import Callable, Iterator
# closing() closes the database at the end. contextmanager lets us write our own "with" block.
from contextlib import closing, contextmanager
# date and timedelta = work with days. Path = a file or folder path.
from datetime import date, timedelta
from pathlib import Path

# Our own project files:
# db = opens the SQLite file. ASSIGNMENTS = who is responsible for which folder.
from repquest import db
# The two demo people and the exercises of Workout A.
from repquest.demo_data import DEMO_PROFILES, WORKOUT_A
# The list of the six students, their folders and their assignments.
from repquest.team_registry import ASSIGNMENTS
# My own two files: the tables and the temporary functions.
from team.mehmet_arif import schema, temporary_features

# The three possible states of a feature. We write each word once here, so we cannot make a typing mistake later.
READY = "ready"
# A temporary function is used in place of the real one.
TEMPORARY = "temporary"
# There is no real function and no temporary one.
NOT_READY = "not ready"

# The list of the 13 team functions: the name of the function -> the file where it is written.
# Every feature function of the team and the module where its owner builds it.
FEATURES: dict[str, str] = {
    "assess_fitness_level": "team.arda.plan_generator",
    "generate_plan": "team.arda.plan_generator",
    "all_exercises": "team.ferhat.exercise_library",
    "search_exercises": "team.ferhat.exercise_library",
    "finish_workout": "team.judith.workout_logger",
    "workout_history": "team.judith.workout_logger",
    "current_streak": "team.judith.workout_logger",
    "award_workout_xp": "team.duru.gamification",
    "game_level": "team.duru.gamification",
    "avatar_stage": "team.duru.gamification",
    "send_friend_request": "team.kelvin.social",
    "accept_friend_request": "team.kelvin.social",
    "weekly_leaderboard": "team.kelvin.social",
}

# Example input for the demo flow. The values are made up.
# The answers that a demo person gives in the level test.
DEMO_ANSWERS = {"push_ups": 20, "squats": 30, "plank_seconds": 60, "training_days": 3}
# Every demo set uses 40 kg and 10 reps.
DEMO_WEIGHT_KG = 40
DEMO_REPS = 10


# PART 1 of this file.
# Choosing the real function or the stand-in --------------------------------------------------------------------------


# Is this function finished? An unfinished starter function contains "raise NotImplementedError".
# We only look at the code of the function. We do not run it, so this check cannot change any data.
def is_ready(function: Callable | None) -> bool:
    """False when the function is missing or its code still mentions ``NotImplementedError``. Never calls it."""
    # The function does not exist, so it is not ready.
    if function is None:
        # Answer "no" and stop here.
        return False
    # __code__ holds the compiled code of a function. co_names is the list of names that the code uses.
    # If "NotImplementedError" is not in that list, the function is ready.
    code = getattr(function, "__code__", None)
    # True = ready. If there is no Python code to look at, we also say that it is ready.
    return code is None or "NotImplementedError" not in code.co_names


# Open the owner's file by its name and take the function out of it. If it is not there, the result is None.
def _real_function(name: str) -> Callable | None:
    # import_module() opens the file, and getattr() takes the function with this name.
    return getattr(importlib.import_module(FEATURES[name]), name, None)


# THE MAIN IDEA OF THE INTEGRATION: give me the name of a feature and I give you the function that works now.
def feature(name: str) -> Callable:
    """The owner's function when it is ready, otherwise its temporary stand-in."""
    # Step 1: look at the real function of the team member. If it is ready, use it.
    real = _real_function(name)
    # Ready: give back the real function, and the lines below do not run.
    if is_ready(real):
        return real
    # Step 2: if it is not ready, look for a temporary function with the same name.
    stand_in = getattr(temporary_features, name, None)
    # Step 3: if there is no temporary function either, stop with a clear message.
    if stand_in is None:
        # raise = stop with an error.
        raise RuntimeError(f"{name} is not ready and has no temporary stand-in")
    # Give back the temporary function.
    return stand_in


# Make a list for the screen: every feature, its owner and its state.
def feature_status() -> list[dict]:
    """Name, owner and state of every feature function: ``ready``, ``temporary`` or ``not ready``."""
    # A dictionary: folder -> student name. "team/arda" becomes "team.arda", like the names in FEATURES.
    owners = {assignment.folder.replace("/", "."): assignment.student for assignment in ASSIGNMENTS}
    # Start with an empty list. We add one line for each feature.
    result = []
    # Check the 13 features one by one and choose one of the three words.
    for name, module in FEATURES.items():
        # The real function is finished.
        if is_ready(_real_function(name)):
            state = READY
        # hasattr() asks: does temporary_features.py have a function with this name?
        elif hasattr(temporary_features, name):
            state = TEMPORARY
        # Neither of them exists.
        else:
            state = NOT_READY
        # rpartition(".")[0] cuts off the last part: "team.arda.plan_generator" becomes "team.arda".
        result.append({"name": name, "owner": owners[module.rpartition(".")[0]], "state": state})
    # Give the finished list back.
    return result


# PART 2 of this file.
# Database ------------------------------------------------------------------------------------------------------------


# Choose which database file the app uses. It works with "with": the choice is valid only inside the block.
# Every feature opens the database with db.connect(), and db.connect() reads the path from this setting.
@contextmanager
def use_database(path: Path | str) -> Iterator[None]:
    """Make ``db.connect()`` open ``path`` inside the ``with`` block, for every feature, and then undo it."""
    # Remember the old setting, so that we can put it back later.
    previous = os.environ.get(db.DB_PATH_ENV)
    # Set the new path.
    os.environ[db.DB_PATH_ENV] = str(path)
    try:
        # "yield" means: now run the code inside the "with" block.
        yield
    # "finally" always runs, also after an error. It puts the old setting back.
    finally:
        # There was no old setting, so remove ours.
        if previous is None:
            del os.environ[db.DB_PATH_ENV]
        # There was an old setting, so write it back.
        else:
            os.environ[db.DB_PATH_ENV] = previous


# Make the database ready. The app calls this when it opens its data. It is safe to run many times.
def prepare_database() -> None:
    """Create the missing tables and starting data in the current database. Safe to run again."""
    # Create the file and the shared basic table.
    db.init_db()
    # closing(...) closes the connection at the end. The second "conn" makes one transaction:
    # everything is saved together, or nothing is saved if there is an error.
    with closing(db.connect()) as conn, conn:
        # Create the 11 tables, then add the starting data. Both functions are in schema.py.
        schema.create_product_tables(conn)
        schema.add_starting_data(conn)


# Count the rows of each table. My screen shows these numbers.
def table_counts() -> dict[str, int]:
    """The number of rows in every product table of the current database."""
    with closing(db.connect()) as conn:
        # The table names come from our own list and not from the user, so it is safe to put them into the SQL text.
        return {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in schema.TABLES}


# PART 3 of this file.
# Flow steps ----------------------------------------------------------------------------------------------------------


# Find the Monday of a week. The weekly leaderboard starts on that day.
def week_start(day: str) -> str:
    """The Monday of the week that contains ``day``."""
    # Change the text "2026-12-24" into a real date.
    value = date.fromisoformat(day)
    # weekday() gives 0 for Monday, 1 for Tuesday, and so on. We go back that many days and return text again.
    return (value - timedelta(days=value.weekday())).isoformat()


# Save the result of the level test and the new weekly plan of one person.
def save_level_and_plan(user_id: str, fitness_level: str, plan: list, assessed_on: str) -> None:
    """Save the level test result and replace the old plan, both in one transaction."""
    # One transaction: the level and the plan are saved together, or none of them.
    with closing(db.connect()) as conn, conn:
        # Add the level. If the person already has one, DO UPDATE changes it. "excluded" means the new values.
        conn.execute(
            """INSERT INTO fitness_levels (user_id, fitness_level, assessed_on) VALUES (?, ?, ?)
               ON CONFLICT (user_id) DO UPDATE
               SET fitness_level = excluded.fitness_level, assessed_on = excluded.assessed_on""",
            (user_id, fitness_level, assessed_on),
        )
        # Delete the old plan, then add the new one row by row.
        conn.execute("DELETE FROM plan_exercises WHERE user_id = ?", (user_id,))
        # One row for each exercise of the plan.
        conn.executemany(
            "INSERT INTO plan_exercises (user_id, day_number, position, exercise_id, set_count) VALUES (?, ?, ?, ?, ?)",
            [(user_id, item["day_number"], item["position"], item["exercise_id"], item["set_count"]) for item in plan],
        )


# Finish a workout. This is the most important step of the flow.
def complete_workout(user_id: str, template_id: str | None, sets: list, training_date: str) -> tuple[str, int]:
    """Finish a workout and ask for its XP. Return the new ``workout_id`` and the XP added."""
    # Step 1: Judith's function saves the workout and its sets, and gives back the new workout ID.
    workout_id = feature("finish_workout")(user_id, template_id, sets, training_date)
    # Step 2: Duru's function gives the XP for this workout. We return the ID and the XP.
    return workout_id, feature("award_workout_xp")(user_id, workout_id)


# Example data for the demo: Workout A has 3 exercises with 3 sets each, so we get 9 sets.
def demo_sets() -> list[dict]:
    """The nine sets of Workout A with example weights and reps."""
    # Return a list. Each item is one set: the exercise, the weight and the reps.
    return [
        {"exercise_id": item.exercise_id, "weight_kg": DEMO_WEIGHT_KG, "reps": DEMO_REPS}
        for item in WORKOUT_A.exercises
        # range(item.set_count) repeats the same exercise, for example 3 times.
        for _ in range(item.set_count)
    ]


# The complete flow for the two demo people. This function is what the demo button runs in the end.
def run_demo_flow(path: Path | str, training_date: str) -> dict:
    """Run the complete flow for both demo profiles in a new database file and return what happened.

    An existing file is refused, so demo workouts can never mix with saved data.
    """
    # Safety: if the file already exists, stop. The demo must never write into real data.
    if Path(path).exists():
        raise FileExistsError(f"the demo flow needs a new database file: {path}")
    # Find the Monday of the week, and start with an empty dictionary for the results.
    monday = week_start(training_date)
    results = {}
    # Use the new file for everything in this block, and create its tables first.
    with use_database(path):
        prepare_database()
        # Do the same steps for Deniz and for Ece.
        for profile in DEMO_PROFILES:
            # A short name for the ID of this person.
            user_id = profile.user_id
            # Step 1: the level test. Step 2: the plan. Then save both.
            level = feature("assess_fitness_level")(DEMO_ANSWERS)
            # 3 training days a week, as in the demo answers.
            plan = feature("generate_plan")(user_id, level, DEMO_ANSWERS["training_days"])
            save_level_and_plan(user_id, level, plan, training_date)
            # Step 3: finish Workout A and get the XP.
            workout_id, xp = complete_workout(user_id, WORKOUT_A.template_id, demo_sets(), training_date)
            # Keep the results of this person. Step 4, the history, is read here.
            results[user_id] = {
                "fitness_level": level,
                "workout_id": workout_id,
                "xp": xp,
                "history": feature("workout_history")(user_id),
            }
        # Step 5: friends. Deniz sends a request and Ece accepts it.
        first, second = (profile.user_id for profile in DEMO_PROFILES)
        # Deniz asks. In the next line, Ece accepts. Look at the order of the names: first the person who acts.
        feature("send_friend_request")(first, second)
        feature("accept_friend_request")(second, first)
        # Step 6: the weekly leaderboard. We ask for it after both people have XP.
        for user_id, result in results.items():
            # Save the list in the results of each person.
            result["leaderboard"] = feature("weekly_leaderboard")(user_id, monday)
    # Give everything back to the caller, so that the screen or a test can use it.
    return {"week_start": monday, "profiles": results, "features": feature_status()}


# This is the function that my screen calls. It runs the demo in a temporary folder.
def run_temporary_demo(folder: Path | str, training_date: str) -> dict:
    """Run the demo flow in a temporary folder inside ``folder`` and delete it afterwards, also after an error."""
    # When the "with" block ends, Python deletes the folder and the demo database in it, also after an error.
    with tempfile.TemporaryDirectory(prefix="demo-", dir=folder) as temporary:
        # Path / "demo.db" makes the full path of the new file. Then run the flow and return its result.
        return run_demo_flow(Path(temporary) / "demo.db", training_date)
