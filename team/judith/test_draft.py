"""Tests of the workout that is being logged. Part of Judith Ilunga's feature."""

import json
import unittest

from repquest.demo_data import WORKOUT_A
from team.judith import draft as drafts

DAY = "2026-12-24"
LAST = {"workout_id": "a" * 32, "template_id": None, "training_date": "2026-12-21", "sets": [
    {"exercise_id": "squat", "weight_kg": 60.0, "reps": 8}, {"exercise_id": "squat", "weight_kg": 62.5, "reps": 6}]}


def texts(item):
    return [(s["weight"], s["reps"], s["done"]) for s in item["sets"]]


class DraftTest(unittest.TestCase):
    def test_exercise_starts_with_the_last_values(self):
        draft = drafts.new_draft(DAY)
        self.assertEqual(texts(drafts.add_exercise(draft, "squat", [LAST])), [("60", "8", False), ("62.5", "6", False)])
        self.assertEqual(texts(drafts.add_exercise(draft, "push_up", [LAST])), [("", "", False)] * 3)
        drafts.add_exercise(draft, "squat", [LAST])
        self.assertEqual([item["exercise_id"] for item in draft["exercises"]], ["squat", "push_up"])

    def test_plan_gives_the_number_of_sets(self):
        draft = drafts.draft_from_plan(DAY, 2, [{"exercise_id": "squat", "set_count": 3}], [LAST])
        self.assertEqual(draft["plan_day"], 2)
        self.assertEqual([s[0] for s in texts(draft["exercises"][0])], ["60", "62.5", "62.5"])

    def test_template_is_only_read(self):
        draft = drafts.new_draft(DAY)
        drafts.fill_from_template(draft, WORKOUT_A, [])
        self.assertEqual((draft["template_id"], [len(item["sets"]) for item in draft["exercises"]]),
                         ("workout_a", [3, 3, 3]))

    def test_new_set_repeats_the_set_before_it(self):
        item = {"exercise_id": "squat", "sets": [{"weight": "60", "reps": "8", "done": True}]}
        self.assertEqual(drafts.add_set(item), {"weight": "60", "reps": "8", "done": False})

    def test_a_done_set_fills_the_next_one_only_when_it_is_empty(self):
        first, second, third = ({"weight": w, "reps": r, "done": False} for w, r in (("60", "8"), ("", ""), ("", "5")))
        item = {"exercise_id": "squat", "sets": [first, second, third]}
        for done in (first, second, third):
            drafts.fill_next_set(item, done)
        self.assertEqual((second["weight"], second["reps"]), ("60", "8"))
        self.assertEqual((third["weight"], third["reps"]), ("", "5"))
        self.assertEqual(drafts.open_sets({"exercises": [item]}), [first, third])  # Never asks about the filled one.

    def test_only_done_sets_with_usable_numbers_count(self):
        draft = drafts.new_draft(DAY)
        draft["exercises"] = [{"exercise_id": "squat", "sets": [
            {"weight": "60", "reps": "8", "done": True}, {"weight": "", "reps": "12", "done": True},
            {"weight": "60", "reps": "", "done": True}, {"weight": "61,5", "reps": "7", "done": False}]}]
        self.assertEqual(drafts.done_sets(draft), [{"exercise_id": "squat", "weight_kg": 60.0, "reps": 8},
                                                   {"exercise_id": "squat", "weight_kg": 0.0, "reps": 12}])
        self.assertEqual(len(drafts.open_sets(draft)), 1)

    def test_impossible_numbers_are_refused(self):
        for weight, reps in (("-1", "5"), ("60", "0"), ("60", "-3"), ("1000", "5"), ("60", "1000"), ("nan", "5"),
                             ("inf", "5"), (".", "5"), ("60", "5.5"), ("abc", "5")):
            with self.subTest(weight=weight, reps=reps):
                self.assertIsNone(drafts.read_set({"weight": weight, "reps": reps}))

    def test_edit_keeps_the_sets_done_and_repeat_does_not(self):
        edit = drafts.draft_from_workout(LAST, LAST["training_date"], edit=True)
        self.assertEqual(edit["replaces"], LAST["workout_id"])
        self.assertEqual(drafts.done_sets(edit), LAST["sets"])
        again = drafts.draft_from_workout(LAST, DAY)
        self.assertEqual((again["replaces"], drafts.done_sets(again), len(drafts.open_sets(again))), (None, [], 2))

    def test_draft_can_be_saved_as_json(self):
        draft = drafts.draft_from_plan(DAY, 1, [{"exercise_id": "squat", "set_count": 2}], [LAST])
        self.assertEqual(json.loads(json.dumps(draft)), draft)


if __name__ == "__main__":
    unittest.main()
