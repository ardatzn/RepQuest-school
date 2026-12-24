"""Draws the pixel character. Its body grows with the muscle groups that the user trains.

``draw`` returns the raw pixels, so this module needs neither Kivy nor image files and can be tested on its own.
The body is built from round shapes in layers. Every layer has a dark outline and three tones, lit from the top left.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from math import hypot

from repquest.contracts import MUSCLE_GROUPS

WIDTH, HEIGHT = 64, 76
_CENTER = 31.5

Tones = tuple[str, str, str, str]  # Outline, shadow, base and light.

SKINS: dict[str, Tones] = {
    "light": ("#5C2E1F", "#E0A07A", "#F8C9A4", "#FFE0C4"),
    "tan": ("#4F2817", "#C47F52", "#E3A577", "#F5C49B"),
    "olive": ("#43240F", "#A66A3C", "#C98B59", "#E0A97A"),
    "brown": ("#2E170C", "#74462A", "#96603D", "#B47E57"),
    "dark": ("#1E0F09", "#4A2A1B", "#66402B", "#85583F"),
}
HAIR_COLORS: dict[str, Tones] = {
    "black": ("#0C0C12", "#1D1D28", "#31313F", "#4C4C60"),
    "brown": ("#1D0F08", "#40240F", "#643A1C", "#87552E"),
    "blond": ("#5A3D0E", "#B98A2E", "#E2B84E", "#F7DC86"),
    "red": ("#3F1208", "#8A2F14", "#B9471F", "#DD6C3B"),
    "blue": ("#0B1B45", "#1C3F9A", "#2F63D8", "#6794F5"),
}
HAIR_STYLES = ("short", "long", "bun", "bald")


@dataclass(frozen=True)
class Outfit:
    """The clothes of one avatar stage."""

    shirt: Tones
    shorts: Tones = ("#0D0E13", "#20222B", "#30333F", "#474B5A")
    shoes: Tones = ("#0D0E13", "#A9AFBF", "#E8EAF0", "#FFFFFF")
    headband: str | None = None
    wristbands: str | None = None
    belt: str | None = None
    cape: Tones | None = None
    crown: bool = False


_GOLD: Tones = ("#4A3205", "#B98517", "#EDB92E", "#FFE27A")


class _Canvas:
    def __init__(self) -> None:
        self.pixels: list[list[str | None]] = [[None] * WIDTH for _ in range(HEIGHT)]

    def layer(self, shapes, tones: Tones, keep=None) -> None:
        """Draw round shapes as one body part. A shape is (x1, y1, radius1, x2, y2, radius2). ``keep`` can cut it."""
        outline, shadow, base, light = tones
        found: dict[tuple[int, int], float] = {}
        for x1, y1, r1, x2, y2, r2 in shapes:
            biggest, dx, dy = max(r1, r2), x2 - x1, y2 - y1
            length = dx * dx + dy * dy
            for y in range(max(0, int(min(y1, y2) - biggest)), min(HEIGHT, int(max(y1, y2) + biggest) + 2)):
                for x in range(max(0, int(min(x1, x2) - biggest)), min(WIDTH, int(max(x1, x2) + biggest) + 2)):
                    t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / length)) if length else 0.0
                    radius = r1 + (r2 - r1) * t
                    px, py = x - x1 - dx * t, y - y1 - dy * t
                    if hypot(px, py) > radius or (keep is not None and not keep(x, y)):
                        continue
                    lit = -(0.55 * px + 0.75 * py) / max(radius, 1.0)
                    found[x, y] = max(found.get((x, y), -9.0), lit)
        for x, y in found:
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if (nx, ny) not in found and 0 <= nx < WIDTH and 0 <= ny < HEIGHT:
                    self.pixels[ny][nx] = outline
        for (x, y), lit in found.items():
            self.pixels[y][x] = light if lit > 0.42 else shadow if lit < -0.38 else base

    def dots(self, color: str, points) -> None:
        for x, y in points:
            if 0 <= x < WIDTH and 0 <= y < HEIGHT:
                self.pixels[y][x] = color

    def recolor(self, tones: Tones, rows, old: Tones) -> None:
        """Change the color of a band across a part, such as a belt on the shirt."""
        swap = dict(zip(old[1:], tones[1:]))
        for y in rows:
            self.pixels[y] = [swap.get(pixel, pixel) for pixel in self.pixels[y]]


def _solid(color: str) -> Tones:
    return ("#0D0E13", color, color, color)


@lru_cache(maxsize=64)
def _draw(outfit: Outfit, growth: tuple[float, ...], skin: str, hair_color: str, hair_style: str):
    grow = dict(zip(MUSCLE_GROUPS, growth))
    skin_tones, hair = SKINS[skin], HAIR_COLORS[hair_color]
    c, canvas = _CENTER, _Canvas()

    shoulder = 9.0 + 3.6 * grow["shoulders"] + 1.4 * grow["chest"]  # From the middle to the shoulder joint.
    cap = 3.1 + 2.0 * grow["shoulders"]
    upper_arm, forearm = 2.5 + 2.3 * grow["arms"], 2.1 + 1.3 * grow["arms"]
    chest = 4.6 + 1.8 * grow["chest"]
    lats = 7.0 + 3.6 * grow["back"]
    waist = 6.4 + 0.8 * grow["core"]
    thigh, calf = 3.4 + 2.1 * grow["legs"], 2.5 + 1.5 * grow["legs"]
    stance = 4.3 + 1.5 * grow["legs"]
    elbow = shoulder + 1.4 + 1.2 * grow["back"] + 0.6 * grow["arms"]

    if outfit.cape:
        canvas.layer([(c - 5, 32, 7, c - 11, 62, 6), (c + 5, 32, 7, c + 11, 62, 6), (c, 34, 9, c, 63, 9)], outfit.cape,
                     keep=lambda x, y: y < 66)
    if hair_style == "long":
        canvas.layer([(c, 13, 10.5, c, 27, 9)], hair)

    # Legs, shoes and shorts.
    for side in (-1, 1):
        x = c + side * stance
        canvas.layer([(x, 50, thigh, x + side * 0.8, 58, thigh * 0.78),
                      (x + side * 0.8, 60, calf, x + side * 0.8, 67, 2.0)], skin_tones)
        canvas.layer([(x + side * 0.6, 70.5, 2.9, x + side * 2.6, 71, 2.7)], outfit.shoes, keep=lambda x, y: y <= 73)
    canvas.layer([(c, 47, waist + 0.6, c, 48, waist + 0.6)]
                 + [(c + side * (stance - 0.4), 48, thigh + 1.0, c + side * stance, 54, thigh + 1.0) for side in (-1, 1)],
                 outfit.shorts, keep=lambda x, y: 45 <= y <= 56)

    # Neck, then the shirt: chest, lats and waist.
    canvas.layer([(c, 23, 3.2 + 1.2 * grow["shoulders"], c, 28, 4.0 + 2.0 * grow["shoulders"])], skin_tones)
    side_x = shoulder - 3.6
    canvas.layer([(c - side_x, 31.5, chest, c - lats + 3.5, 38, 3.6), (c + side_x, 31.5, chest, c + lats - 3.5, 38, 3.6),
                  (c - 1.5, 32, chest + 1, c + 1.5, 32, chest + 1),
                  (c, 37, lats - 0.5, c, 45, waist)],
                 outfit.shirt, keep=lambda x, y: 27 <= y <= 47 and not (y < 30 and abs(x - c) < 4.2 - (y - 27)))
    dark = outfit.shirt[1]
    if grow["chest"] > 0.12:  # The line under the chest and between its halves.
        reach, low = int(side_x + chest * 0.3), int(33.5 + chest * 0.45)
        canvas.dots(dark, [(int(c + 0.5 + side * i) - (side < 0), low - (i > reach - 2)) for side in (-1, 1)
                           for i in range(1, reach)])
        canvas.dots(dark, [(int(c + dx), y) for y in range(31, low) for dx in (0.5,)])
    if grow["core"] > 0.12:  # Abs under the shirt.
        for row in range(3 if grow["core"] > 0.4 else 2):
            canvas.dots(dark, [(int(c + dx), 39 + 3 * row) for dx in (-3, -2, 3, 4)])
        canvas.dots(dark, [(int(c + 0.5), y) for y in range(38, 45)])
    if outfit.belt:
        canvas.recolor(_GOLD, range(45, 48), outfit.shirt)
        canvas.dots(outfit.belt, [(int(c) + dx, y) for dx in (-1, 0, 1, 2) for y in (45, 46, 47)])

    # Arms in front of the body.
    for side in (-1, 1):
        joint, bend, hand = c + side * shoulder, c + side * elbow, c + side * (elbow + 0.6)
        canvas.layer([(joint, 31, cap, joint + side * 0.8, 33, cap), (joint + side * 0.4, 33, upper_arm, bend, 39, upper_arm * 0.92),
                      (bend, 41, forearm, hand, 47, 1.9), (hand, 49.5, 2.5, hand, 50, 2.4)], skin_tones)
        if outfit.wristbands:
            for y in (46, 47):
                row = canvas.pixels[y]
                for x in range(int(hand - 4), int(hand + 5)):
                    if row[x] in skin_tones[1:]:
                        row[x] = outfit.wristbands

    # Head: ears, face, hair, eyes and mouth.
    canvas.layer([(c - 9, 16, 1.8, c - 9, 17, 1.8), (c + 9, 16, 1.8, c + 9, 17, 1.8)], skin_tones)
    canvas.layer([(c, 13, 9.2, c, 17, 7.6)], skin_tones)
    if hair_style != "bald":
        fringe = {0: 11, 1: 11, 2: 12, 3: 11, 4: 10, 5: 10, 6: 11, 7: 13, 8: 15, 9: 16}
        canvas.layer([(c, 11.5, 10.2, c, 13, 9.8)], hair, keep=lambda x, y: y <= fringe.get(int(abs(x - c + 1.5)), 16))
        if hair_style == "bun":
            canvas.layer([(c, 4.2, 3.2, c, 4.6, 3.2)], hair)
        elif hair_style == "short":
            canvas.dots(hair[2], [(27, 2), (28, 1), (33, 1), (34, 1), (38, 2)])
    for side in (-1, 1):
        x = int(c + 0.5) + (3 if side > 0 else -5)
        canvas.dots("#15161C", [(x, 15), (x, 16), (x, 17), (x + 1, 15), (x + 1, 16), (x + 1, 17)])
        canvas.dots("#FFFFFF", [(x + (side < 0), 15)])
    canvas.dots(skin_tones[0], [(31, 21), (32, 21), (30, 20), (33, 20)])
    if outfit.headband:
        for y in (9, 10):
            row = canvas.pixels[y]
            for x in range(WIDTH):
                if row[x] in hair[1:] or row[x] in skin_tones[1:]:
                    row[x] = outfit.headband
    if outfit.crown:
        canvas.layer([(c - 7, 4, 1.6, c + 7, 4, 1.6)], _GOLD)
        for x in (24, 31, 38):
            canvas.dots(_GOLD[2], [(x, 1), (x + 1, 1), (x, 2), (x + 1, 2), (x, 0)])
        canvas.dots("#FF5C7A", [(31, 4), (32, 4)])
    return tuple(tuple(row) for row in canvas.pixels)


def draw(outfit: Outfit, growth: dict[str, float], skin: str = "light", hair_color: str = "black",
         hair_style: str = "short") -> tuple[tuple[str | None, ...], ...]:
    """The character as rows of ``#RRGGBB`` colors from top to bottom. ``None`` is transparent.

    ``growth`` gives every muscle group a size from 0 to 1. Missing groups are 0.
    """
    sizes = tuple(round(max(0.0, min(1.0, growth.get(muscle, 0.0))), 2) for muscle in MUSCLE_GROUPS)
    return _draw(outfit, sizes, skin, hair_color, hair_style)
