"""Friends and weekly leaderboard. Owner: Kelvin Chukwukelu.

Expected behavior and the acceptance example: see README.md in this folder.

Rules from the shared contract:
- Friendship links two ``user_id`` values. It can be shown with the two demo profiles.
- A week runs Monday to Sunday and is identified by its Monday as ``YYYY-MM-DD``.
- The leaderboard ranks by XP earned in the selected week, not by total XP.

Like the other features, the functions open the database with ``db.connect()``.
"""

from __future__ import annotations

from contextlib import closing
from datetime import date, timedelta

from repquest import db

# The states of ``friendship_status``.
NONE, SENT, RECEIVED, FRIENDS = "none", "sent", "received", "friends"


def friendship_status(user_id: str, other_id: str) -> str:
    """``none``, ``sent`` (``other_id`` must accept), ``received`` (``user_id`` must accept) or ``friends``."""
    with closing(db.connect()) as conn:
        row = conn.execute(
            """SELECT requester_id, status FROM friendships
               WHERE (requester_id = :me AND addressee_id = :other) OR (requester_id = :other AND addressee_id = :me)""",
            {"me": user_id, "other": other_id},
        ).fetchone()
    if row is None:
        return NONE
    if row["status"] == "accepted":
        return FRIENDS
    return SENT if row["requester_id"] == user_id else RECEIVED


def send_friend_request(from_user_id: str, to_user_id: str) -> None:
    """Send a friend request. Only one request between two people is possible, whoever asks first."""
    if from_user_id == to_user_id:
        raise ValueError("nobody can be their own friend")
    if friendship_status(from_user_id, to_user_id) != NONE:
        raise ValueError(f"there is already a request or friendship between {from_user_id} and {to_user_id}")
    with closing(db.connect()) as conn, conn:
        conn.execute("INSERT INTO friendships (requester_id, addressee_id) VALUES (?, ?)", (from_user_id, to_user_id))


def accept_friend_request(user_id: str, from_user_id: str) -> None:
    """Accept a pending friend request from ``from_user_id``. Only the person who was asked can accept it."""
    with closing(db.connect()) as conn, conn:
        accepted = conn.execute(
            """UPDATE friendships SET status = 'accepted'
               WHERE requester_id = ? AND addressee_id = ? AND status = 'pending'""",
            (from_user_id, user_id),
        ).rowcount
        if not accepted:
            raise ValueError(f"{user_id} has no pending friend request from {from_user_id}")


def week_of(day: str) -> str:
    """The Monday of the week that contains ``day``."""
    value = date.fromisoformat(day)
    return (value - timedelta(days=value.weekday())).isoformat()


def move_week(week_start: str, weeks: int) -> str:
    """The Monday ``weeks`` weeks later, or earlier when negative."""
    return (date.fromisoformat(week_start) + timedelta(weeks=weeks)).isoformat()


def weekly_leaderboard(user_id: str, week_start: str) -> list:
    """Return ``user_id`` and their friends ranked by XP earned in the week starting ``week_start``.

    Each row is a dict with ``rank``, ``user_id``, ``display_name`` and ``week_xp``. Equal XP gives an equal rank.
    """
    if week_of(week_start) != week_start:
        raise ValueError(f"week_start must be a Monday: {week_start}")
    with closing(db.connect()) as conn:
        rows = conn.execute(
            """SELECT RANK() OVER (ORDER BY week_xp DESC) AS rank, user_id, display_name, week_xp
               FROM (SELECT profiles.user_id, profiles.display_name,
                            (SELECT COALESCE(SUM(xp), 0) FROM xp_awards JOIN workouts USING (workout_id)
                             WHERE workouts.user_id = profiles.user_id
                               AND earned_date >= :monday AND earned_date < :next_monday) AS week_xp
                     FROM profiles
                     WHERE profiles.user_id = :me
                        OR profiles.user_id IN (SELECT addressee_id FROM friendships
                                                WHERE requester_id = :me AND status = 'accepted')
                        OR profiles.user_id IN (SELECT requester_id FROM friendships
                                                WHERE addressee_id = :me AND status = 'accepted'))
               ORDER BY rank, display_name""",
            {"me": user_id, "monday": week_start, "next_monday": move_week(week_start, 1)},
        ).fetchall()
    return [dict(row) for row in rows]
