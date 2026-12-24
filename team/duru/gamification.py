"""XP, game level and avatar progression. Owner: Duru Göktaş.

Expected behavior and the acceptance example: see README.md in this folder.

Rules from the shared contract:
- XP is awarded per completed ``workout_id``. The same ``workout_id`` never gives XP twice.
- Each XP award keeps the date it was earned, so the weekly leaderboard can sum XP for one week.
- The game level comes only from XP. It is separate from the fitness level of the level test.

Like the other features, the functions open the database with ``db.connect()``.
"""

from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass, field

from repquest import db

XP_PER_SET = 10
XP_PER_LEVEL = 100


@dataclass(frozen=True)
class AvatarStage:
    """A look of the avatar. ``rows`` replaces rows of the pixel art, ``colors`` adds or replaces its colors."""

    name: str
    first_level: int
    colors: dict[str, str]
    rows: dict[int, str] = field(default_factory=dict)


HEADBAND = {1: "...rrrrrr..."}
BELT = {10: "...gggggg..."}
CROWN = {0: "...g.gg.g...", 1: "...gggggg..."}
AVATAR_STAGES: tuple[AvatarStage, ...] = (
    AvatarStage("Rookie", 1, {"b": "#1F6FEB"}),
    AvatarStage("Athlete", 3, {"b": "#3FB950", "r": "#F85149"}, HEADBAND),
    AvatarStage("Champion", 6, {"b": "#DB6D28", "r": "#F85149", "g": "#E3B341"}, {**HEADBAND, **BELT}),
    AvatarStage("Legend", 10, {"b": "#A371F7", "g": "#E3B341"}, {**CROWN, **BELT}),
)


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


def xp_history(user_id: str) -> list[dict]:
    """The XP awards of ``user_id``, newest first, as dicts with ``workout_id``, ``xp`` and ``earned_date``."""
    with closing(db.connect()) as conn:
        rows = conn.execute(
            """SELECT workout_id, xp, earned_date FROM xp_awards JOIN workouts USING (workout_id)
               WHERE user_id = ? ORDER BY earned_date DESC, xp_awards.rowid DESC""",
            (user_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def game_level(total_xp: int) -> int:
    """Return the game level for ``total_xp``. Level 1 at 0 XP, and one more level for every ``XP_PER_LEVEL``."""
    if total_xp < 0:
        raise ValueError(f"total XP cannot be negative: {total_xp}")
    return 1 + total_xp // XP_PER_LEVEL


def xp_into_level(total_xp: int) -> int:
    """The XP earned since the current game level started."""
    return total_xp - (game_level(total_xp) - 1) * XP_PER_LEVEL


def avatar_look(level: int) -> AvatarStage:
    """The avatar stage with its look for game ``level``."""
    if level < 1:
        raise ValueError(f"game levels start at 1: {level}")
    return [stage for stage in AVATAR_STAGES if level >= stage.first_level][-1]


def avatar_stage(level: int) -> str:
    """Return the avatar stage shown for game ``level``."""
    return avatar_look(level).name
