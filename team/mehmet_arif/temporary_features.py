"""TEMPORARY stand-ins for features their owners have not built yet. Not finished feature work.

They exist only so that the complete flow can run and be tested. Each function has the same name and parameters as the
starter function it stands in for. ``integration.feature`` stops using a stand-in as soon as the owner's function is
ready; the stand-in can then be deleted.

Like the real functions, they take no file path and open the database with ``db.connect()``.
"""

# WHAT THIS FILE DOES: it holds 8 simple functions that I used while the features of the others were not ready.
# They have the same names as the real functions, so integration.py can exchange them automatically.
# In version 2.0.0 all real functions are ready, so the app does not use this file. Some tests still use it.
#
# This line lets us write modern type hints on older Python versions.
from __future__ import annotations

# uuid makes random IDs that do not repeat.
import uuid
# closing() closes the database at the end of a "with" block.
from contextlib import closing
# date and timedelta = work with days.
from datetime import date, timedelta

# db opens the database. WORKOUT_A is the ready-made workout from the shared demo data.
from repquest import db
from repquest.demo_data import WORKOUT_A

# The fixed XP for each set. Workout A has 9 sets, so it gives 90 XP.
XP_PER_SET = 10


# 1) LEVEL TEST. The simplest version: the answers are not used and the result is always "beginner".
def assess_fitness_level(answers: dict) -> str:
    """TEMPORARY for Arda Tözün. There are no level rules here: every answer gives ``beginner``."""
    # Always the same answer.
    return "beginner"


# 2) PLAN. It puts the exercises of Workout A on every training day.
def generate_plan(user_id: str, fitness_level: str, days_per_week: int) -> list:
    """TEMPORARY for Arda Tözün. The plan is not personal: Workout A on every training day."""
    # The two "for" words make one row for each day and each exercise.
    return [
        {"day_number": day, "position": position, "exercise_id": item.exercise_id, "set_count": item.set_count}
        for day in range(1, days_per_week + 1)
        for position, item in enumerate(WORKOUT_A.exercises, start=1)
    ]


# 3) FINISH A WORKOUT. It saves one workout and all its sets.
def finish_workout(user_id: str, template_id: str | None, sets: list, training_date: str) -> str:
    """TEMPORARY for Judith Ilunga. Save the workout with all its sets, or nothing. Return the new ``workout_id``.

    Each set is a dict with ``exercise_id``, ``weight_kg`` and ``reps``, in the order the sets were done.
    """
    # A workout without sets makes no sense, so we stop here.
    if not sets:
        # Stop with a clear error message.
        raise ValueError("a finished workout needs at least one set")
    # Make a new ID with 32 characters. The table "workouts" accepts only this format.
    workout_id = uuid.uuid4().hex
    # "conn" as a context manager is one transaction: an error in any set also removes the workout row.
    # Open the database and start one transaction: everything is saved, or nothing.
    with closing(db.connect()) as conn, conn:
        # First save the workout itself: who did it, which template and on which day.
        conn.execute(
            "INSERT INTO workouts (workout_id, user_id, template_id, training_date) VALUES (?, ?, ?, ?)",
            (workout_id, user_id, template_id, training_date),
        )
        # Then save the sets one by one. enumerate(..., start=1) gives the set numbers 1, 2, 3 and so on.
        for set_number, item in enumerate(sets, start=1):
            # One row for each set: workout ID, set number, exercise, weight and reps.
            conn.execute(
                "INSERT INTO workout_sets (workout_id, set_number, exercise_id, weight_kg, reps) "
                "VALUES (?, ?, ?, ?, ?)",
                (workout_id, set_number, item["exercise_id"], item["weight_kg"], item["reps"]),
            )
    # Give back the new ID. The XP function needs it.
    return workout_id


# 4) HISTORY. It returns the finished workouts of one person.
def workout_history(user_id: str) -> list:
    """TEMPORARY for Judith Ilunga. The finished workouts of ``user_id``, newest first."""
    # Only reading here, so we need no transaction.
    with closing(db.connect()) as conn:
        # The small SELECT in the brackets counts the sets of each workout.
        # ORDER BY ... DESC puts the newest workout first.
        rows = conn.execute(
            """SELECT workout_id, template_id, training_date,
                      (SELECT COUNT(*) FROM workout_sets WHERE workout_sets.workout_id = workouts.workout_id)
                      AS set_count
               FROM workouts WHERE user_id = ? ORDER BY training_date DESC, finished_at DESC""",
            (user_id,),
        ).fetchall()
    # Change each database row into a normal Python dictionary.
    return [dict(row) for row in rows]


# 5) XP. It gives 10 XP for each set, but only once for each workout.
def award_workout_xp(user_id: str, workout_id: str) -> int:
    """TEMPORARY for Duru Göktaş. A fixed 10 XP per set, dated on the training day. 0 when already awarded."""
    # Open the database and start one transaction.
    with closing(db.connect()) as conn, conn:
        # Find the workout. It must belong to this person.
        workout = conn.execute(
            "SELECT training_date FROM workouts WHERE workout_id = ? AND user_id = ?", (workout_id, user_id)
        ).fetchone()
        # No workout was found: it does not exist or it belongs to another person.
        if workout is None:
            # Stop with a clear error message.
            raise ValueError(f"{user_id} has no finished workout {workout_id}")
        # Count the sets and calculate the XP.
        set_count = conn.execute("SELECT COUNT(*) FROM workout_sets WHERE workout_id = ?", (workout_id,)).fetchone()[0]
        # For example, 9 sets x 10 = 90 XP.
        xp = set_count * XP_PER_SET
        # Try to save the XP. If this workout already has XP, DO NOTHING skips it.
        # rowcount tells us how many rows were added: 1 = saved now, 0 = it was already there.
        added = conn.execute(
            "INSERT INTO xp_awards (workout_id, xp, earned_date) VALUES (?, ?, ?) ON CONFLICT (workout_id) DO NOTHING",
            (workout_id, xp, workout["training_date"]),
        ).rowcount
    # Return the XP that was added now. The second time this is 0.
    return xp if added else 0


# 6) SEND A FRIEND REQUEST. The status is 'pending' by itself, because the table has this default value.
def send_friend_request(from_user_id: str, to_user_id: str) -> None:
    """TEMPORARY for Kelvin Chukwukelu. Save a pending request."""
    with closing(db.connect()) as conn, conn:
        # Save who asked and who was asked.
        conn.execute("INSERT INTO friendships (requester_id, addressee_id) VALUES (?, ?)", (from_user_id, to_user_id))


# 7) ACCEPT A FRIEND REQUEST. It changes the status from 'pending' to 'accepted'.
def accept_friend_request(user_id: str, from_user_id: str) -> None:
    """TEMPORARY for Kelvin Chukwukelu. Only the person who was asked (``user_id``) can accept."""
    # Open the database and start one transaction.
    with closing(db.connect()) as conn, conn:
        # The WHERE part checks three things: who asked, who was asked, and that the request is still waiting.
        accepted = conn.execute(
            """UPDATE friendships SET status = 'accepted'
               WHERE requester_id = ? AND addressee_id = ? AND status = 'pending'""",
            (from_user_id, user_id),
        ).rowcount
        # 0 rows were changed, so there was no request to accept.
        if not accepted:
            # Stop with a clear error message.
            raise ValueError(f"{user_id} has no pending friend request from {from_user_id}")


# 8) WEEKLY LEADERBOARD. It shows you and your friends, sorted by the XP of one week.
def weekly_leaderboard(user_id: str, week_start: str) -> list:
    """TEMPORARY for Kelvin Chukwukelu. ``user_id`` and accepted friends by XP earned from Monday to Sunday."""
    # The week must start on a Monday. weekday() gives 0 for Monday.
    monday = date.fromisoformat(week_start)
    # The day is not a Monday, so stop with an error.
    if monday.weekday() != 0:
        raise ValueError(f"week_start must be a Monday: {week_start}")
    # Sunday is 6 days after Monday.
    sunday = monday + timedelta(days=6)
    with closing(db.connect()) as conn:
        # How the SQL works, step by step:
        #   LEFT JOIN  = connect people to their workouts and XP. People without XP stay in the list.
        #   BETWEEN    = count only XP from Monday to Sunday.
        #   SUM        = add the XP of one person. COALESCE changes "nothing" into 0.
        #   WHERE      = only me, the people I asked, and the people who asked me, if the request was accepted.
        #   GROUP BY   = one line for each person.
        #   ORDER BY   = the most XP first. If two people have the same XP, sort them by name.
        rows = conn.execute(
            """SELECT profiles.user_id, profiles.display_name, COALESCE(SUM(xp_awards.xp), 0) AS week_xp
               FROM profiles
               LEFT JOIN workouts ON workouts.user_id = profiles.user_id
               LEFT JOIN xp_awards ON xp_awards.workout_id = workouts.workout_id
                                  AND xp_awards.earned_date BETWEEN :monday AND :sunday
               WHERE profiles.user_id = :user_id
                  OR profiles.user_id IN (SELECT addressee_id FROM friendships
                                          WHERE requester_id = :user_id AND status = 'accepted')
                  OR profiles.user_id IN (SELECT requester_id FROM friendships
                                          WHERE addressee_id = :user_id AND status = 'accepted')
               GROUP BY profiles.user_id
               ORDER BY week_xp DESC, profiles.display_name""",
            {"user_id": user_id, "monday": monday.isoformat(), "sunday": sunday.isoformat()},
        ).fetchall()
    # Change each database row into a normal Python dictionary.
    return [dict(row) for row in rows]
