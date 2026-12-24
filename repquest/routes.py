"""The screens that open above a tab and the ways to reach them. Shared file. It does not import Kivy.

A route is a screen name, with an argument after a colon when the screen needs one: ``exercise:bench_press``.
"""

from __future__ import annotations

from repquest.team_registry import ARDA, DURU, FERHAT, JUDITH, KELVIN, MEHMET_ARIF

WELCOME = "welcome"
SETTINGS = "settings"
HISTORY = "history"
WORKOUT = "workout"
EXERCISE = "exercise"
PLAN_DAY = "plan_day"

LOG = JUDITH.screen_name
LIBRARY = FERHAT.screen_name
PLAN = ARDA.screen_name
AWARDS = DURU.screen_name
LEADERBOARD = KELVIN.screen_name
DATABASE = MEHMET_ARIF.screen_name

# How a person reaches each team screen, as the README files describe it.
WAYS: dict[str, tuple[str, ...]] = {
    DATABASE: ("Settings → Version (tap 5 times)",),
    PLAN: ("Training → Level test",),
    LIBRARY: ("Training → Exercise library", "Workout → Add exercise"),
    LOG: ("Today → Start workout", "Training → Start"),
    AWARDS: ("Character → Stages and awards",),
    LEADERBOARD: ("Progress → Leaderboard",),
}


def route(screen: str, argument: object = "") -> str:
    return f"{screen}:{argument}" if argument != "" else screen


def split(name: str) -> tuple[str, str]:
    """The screen name and the argument of a route."""
    screen, _, argument = name.partition(":")
    return screen, argument
