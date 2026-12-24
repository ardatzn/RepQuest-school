"""The pixel character. No Kivy window."""

import re
import unittest

from repquest import character
from repquest.contracts import MUSCLE_GROUPS
from team.duru.gamification import AVATAR_STAGES

OUTFIT = AVATAR_STAGES[0].outfit


def filled(rows):
    return sum(pixel is not None for row in rows for pixel in row)


class CharacterTest(unittest.TestCase):
    def test_size_and_colors(self):
        for stage in AVATAR_STAGES:
            for style in character.HAIR_STYLES:
                rows = character.draw(stage.outfit, dict.fromkeys(MUSCLE_GROUPS, 1), hair_style=style)
                with self.subTest(stage=stage.name, style=style):
                    self.assertEqual({len(row) for row in rows}, {character.WIDTH})
                    self.assertEqual(len(rows), character.HEIGHT)
                    for row in rows:
                        self.assertIsNone(row[0])  # Nothing is cut off at the sides.
                        self.assertIsNone(row[-1])
                        for pixel in row:
                            self.assertTrue(pixel is None or re.fullmatch("#[0-9A-Fa-f]{6}", pixel), pixel)

    def test_every_muscle_group_changes_the_body(self):
        small = character.draw(OUTFIT, {})
        for muscle in MUSCLE_GROUPS:
            with self.subTest(muscle=muscle):
                self.assertNotEqual(character.draw(OUTFIT, {muscle: 1}), small)
        everything = character.draw(OUTFIT, dict.fromkeys(MUSCLE_GROUPS, 1))
        self.assertGreater(filled(everything), filled(small) * 1.2)

    def test_every_look_is_different(self):
        looks = [character.draw(OUTFIT, {}, skin=skin) for skin in character.SKINS]
        looks += [character.draw(OUTFIT, {}, hair_style=style) for style in ("long", "bun", "bald")]
        looks += [character.draw(OUTFIT, {}, hair_color=color) for color in character.HAIR_COLORS if color != "black"]
        looks += [character.draw(stage.outfit, {}) for stage in AVATAR_STAGES[1:]]
        self.assertEqual(len(set(looks)), len(looks))

    def test_growth_outside_its_limits_is_kept_inside(self):
        self.assertEqual(character.draw(OUTFIT, {"arms": 9}), character.draw(OUTFIT, {"arms": 1}))
        self.assertEqual(character.draw(OUTFIT, {"arms": -1}), character.draw(OUTFIT, {}))


if __name__ == "__main__":
    unittest.main()
