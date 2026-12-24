"""Shows the pixel character of ``repquest.character`` with sharp pixels, a soft light and a small breathing movement."""

from __future__ import annotations

from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, Rectangle
from kivy.graphics.texture import Texture
from kivy.metrics import dp
from kivy.uix.widget import Widget

from repquest import character, theme
from repquest.features import Summary

_WAIST = 44  # The row that is left out when the character breathes out, which moves everything above it down.
_BREATH = 0.75  # Seconds


def _texture(rows) -> Texture:
    data = bytearray()
    for pixels in reversed(rows):  # OpenGL starts at the bottom row.
        for color in pixels:
            data += bytes.fromhex(color[1:]) + b"\xff" if color else b"\0\0\0\0"
    data = bytes(data)
    texture = Texture.create(size=(len(rows[0]), len(rows)), colorfmt="rgba")
    texture.mag_filter = texture.min_filter = "nearest"

    def fill(target) -> None:
        target.blit_buffer(data, colorfmt="rgba", bufferfmt="ubyte")

    texture.add_reload_observer(fill)
    fill(texture)
    return texture


class CharacterView(Widget):
    """The character of one person, as large as fits. It breathes only while it is on the screen."""

    def __init__(self, glow: bool = True, **kwargs):
        super().__init__(**kwargs)
        self._frames: list[Texture] = []
        self._out = False
        with self.canvas:
            self._glow_colors = []
            self._glows = []
            for _ in range(3 if glow else 0):
                self._glow_colors.append(Color(*theme.CLEAR))
                self._glows.append(Ellipse())
            Color(0, 0, 0, 0.35)
            self._shadow = Ellipse()
            Color(1, 1, 1, 1)
            self._picture = Rectangle(size=(0, 0))
        self.bind(pos=self._place, size=self._place, parent=self._breathe)
        self._event = None

    def show(self, summary: Summary, **look) -> None:
        """Draw the stage and the muscles of ``summary``. ``look`` can try another skin or hair."""
        chosen = {key: summary.settings[key] for key in ("skin", "hair_color", "hair_style")}
        self.show_look(summary.stage, summary.growth, **{**chosen, **look})

    def show_look(self, stage, growth: dict, skin: str, hair_color: str, hair_style: str) -> None:
        rows = character.draw(stage.outfit, growth, skin, hair_color, hair_style)
        empty = (None,) * character.WIDTH
        self._frames = [_texture(rows), _texture((empty, *rows[:_WAIST], *rows[_WAIST + 1:]))]
        for color, alpha in zip(self._glow_colors, (0.07, 0.09, 0.12)):
            color.rgba = theme.rgba(stage.color, alpha)
        self._place()

    def _breathe(self, *_args) -> None:
        if self._event:
            self._event.cancel()
        self._event = Clock.schedule_interval(self._next_frame, _BREATH) if self.parent else None

    def _next_frame(self, _dt) -> None:
        if self._frames and self.get_root_window():
            self._out = not self._out
            self._picture.texture = self._frames[self._out]

    def _place(self, *_args) -> None:
        if not self._frames:
            return
        # Whole screen pixels per character pixel keep every pixel the same size.
        scale = min(self.width / character.WIDTH, self.height / character.HEIGHT)
        scale = max(1, int(scale)) if scale >= 2 else scale
        width, height = character.WIDTH * scale, character.HEIGHT * scale
        middle_x, middle_y = self.x + self.width / 2, self.y + self.height / 2
        left, bottom = round(middle_x - width / 2), round(middle_y - height / 2)
        self._picture.texture = self._frames[self._out]
        self._picture.pos, self._picture.size = (left, bottom), (width, height)
        self._shadow.size = (width * 0.5, height * 0.07)
        self._shadow.pos = (middle_x - width * 0.25, bottom)
        for glow, part in zip(self._glows, (1.0, 0.76, 0.52)):
            side = min(max(width, height) * 1.05, self.height + dp(8)) * part
            glow.size, glow.pos = (side, side), (middle_x - side / 2, middle_y - side / 2)
