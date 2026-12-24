"""The workout that is being logged, before it is finished. Part of Judith Ilunga's feature.

A draft is a plain dict, so it can be saved as JSON and is still there after the app was closed:
``{"day": "2026-12-24", "plan_day": 2, "template_id": None, "replaces": None, "exercises": [...]}``. An exercise is
``{"exercise_id": "squat", "sets": [...]}`` and a set is ``{"weight": "40", "reps": "8", "done": False}`` with the texts
of the two fields. Only sets that are done become part of the finished workout. No Kivy.
"""

from __future__ import annotations

from collections.abc import Iterable

from repquest import stats
from repquest.contracts import WorkoutTemplate

MAX_WEIGHT, MAX_REPS = 999, 999
DEFAULT_SETS = 3


def new_draft(day: str, plan_day: int | None = None) -> dict:
    return {"day": day, "plan_day": plan_day, "template_id": None, "replaces": None, "exercises": []}


def _set(weight: float | None, reps: int | None, done: bool = False) -> dict:
    return {"weight": "" if weight is None else stats.kg_text(weight), "reps": "" if reps is None else str(reps),
            "done": done}


def add_exercise(draft: dict, exercise_id: str, history: list, set_count: int | None = None) -> dict:
    """Add an exercise with the weights and reps of the last time. An exercise that is already there is returned."""
    for item in draft["exercises"]:
        if item["exercise_id"] == exercise_id:
            return item
    last = stats.last_sets(history, exercise_id)
    count = set_count or len(last) or DEFAULT_SETS
    sets = [_set(last[min(n, len(last) - 1)]["weight_kg"], last[min(n, len(last) - 1)]["reps"]) if last
            else _set(None, None) for n in range(count)]
    item = {"exercise_id": exercise_id, "sets": sets}
    draft["exercises"].append(item)
    return item


def add_set(item: dict) -> dict:
    """Add a set with the values of the set before it."""
    last = item["sets"][-1] if item["sets"] else {"weight": "", "reps": ""}
    new = {"weight": last["weight"], "reps": last["reps"], "done": False}
    item["sets"].append(new)
    return new


def fill_next_set(item: dict, done: dict) -> None:
    """Give the set after ``done`` the same numbers when it is still empty, because sets are often repeated.

    The person did not type these numbers. ``filled`` marks them, so ``open_sets`` does not ask about them.
    """
    position = next(n for n, other in enumerate(item["sets"]) if other is done)
    for following in item["sets"][position + 1:position + 2]:
        if not (following["weight"] or following["reps"]):
            following["weight"], following["reps"], following["filled"] = done["weight"], done["reps"], True


def draft_from_plan(day: str, plan_day: int, items: Iterable[dict], history: list) -> dict:
    """A draft with the exercises of one training day of the plan."""
    draft = new_draft(day, plan_day)
    for item in items:
        add_exercise(draft, item["exercise_id"], history, item["set_count"])
    return draft


def fill_from_template(draft: dict, template: WorkoutTemplate, history: list) -> None:
    """Add the exercises of a template such as Workout A."""
    draft["template_id"] = template.template_id
    for item in template.exercises:
        add_exercise(draft, item.exercise_id, history, item.set_count)


def draft_from_workout(workout: dict, day: str, edit: bool = False) -> dict:
    """A draft with the sets of a finished workout: to do it again, or to ``edit`` it with every set done."""
    draft = new_draft(day)
    draft["template_id"] = workout["template_id"]
    draft["replaces"] = workout["workout_id"] if edit else None
    for exercise_id, sets in stats.by_exercise(workout["sets"]).items():
        draft["exercises"].append({
            "exercise_id": exercise_id, "sets": [_set(item["weight_kg"], item["reps"], edit) for item in sets]})
    return draft


def read_set(item: dict) -> dict | None:
    """The weight and reps of one set, or None when a number is missing or not possible. No weight means 0 kg."""
    try:
        weight = float(item["weight"].replace(",", ".") or 0)
        reps = int(item["reps"])
    except ValueError:
        return None
    if not (0 <= weight <= MAX_WEIGHT and 1 <= reps <= MAX_REPS):  # Also refuses "nan" and "inf".
        return None
    return {"weight_kg": weight, "reps": reps}


def done_sets(draft: dict) -> list[dict]:
    """The sets that are done, as ``finish_workout`` needs them."""
    return [{"exercise_id": exercise["exercise_id"], **values}
            for exercise in draft["exercises"] for item in exercise["sets"]
            if item["done"] and (values := read_set(item))]


def open_sets(draft: dict) -> list[dict]:
    """The sets that have usable numbers but are not done, without the ones that only repeat the set before."""
    return [item for exercise in draft["exercises"] for item in exercise["sets"]
            if not item["done"] and not item.get("filled") and read_set(item)]
