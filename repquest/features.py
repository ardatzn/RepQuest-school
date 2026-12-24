"""Connects the screens to the team features: the prepared database and the values Home and Hero show. Shared file.

This module does not import Kivy, so it can be tested on its own.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path

from repquest import db
from team.arda import plan_generator
from team.duru import gamification
from team.ferhat import exercise_library
from team.judith import workout_logger
from team.mehmet_arif import integration


@contextmanager
def open_data(path: Path | str) -> Iterator[None]:
    """Use the database ``path`` for every feature inside the ``with`` block, with all tables and the full library."""
    with integration.use_database(path):
        integration.prepare_database()
        with closing(db.connect()) as conn, conn:
            exercise_library.add_to_database(conn)
        yield


@dataclass(frozen=True)
class Summary:
    """What Home and Hero show about one profile."""

    game_level: int = 1
    xp_into_level: int = 0
    xp_for_next_level: int = gamification.XP_PER_LEVEL
    look: gamification.AvatarStage = gamification.AVATAR_STAGES[0]
    fitness_level: str | None = None
    streak: int = 0


NEW_PROFILE = Summary()


def read_summary(path: Path | str, user_id: str, today: str) -> Summary:
    """The saved progress of ``user_id``. It only reads: before the tables exist, everybody is a new profile."""
    with closing(db.connect(path)) as conn:
        if "xp_awards" not in db.table_names(conn):
            return NEW_PROFILE
    with integration.use_database(path):
        xp = gamification.total_xp(user_id)
        level = gamification.game_level(xp)
        return Summary(
            game_level=level,
            xp_into_level=gamification.xp_into_level(xp),
            look=gamification.avatar_look(level),
            fitness_level=plan_generator.saved_level(user_id),
            streak=workout_logger.current_streak(user_id, today),
        )
