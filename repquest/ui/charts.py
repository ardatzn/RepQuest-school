"""The charts of the app: bars per week, a line over time and bars per muscle group. A tap shows the exact value.

Each chart has one series and one color, thin marks and a quiet grid. Texts keep the text colors.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date

from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.widget import Widget

from repquest import theme
from repquest.ui.widgets import LevelBar, column, ensure_fonts, label, row


def nice_ticks(low: float, high: float, count: int = 3) -> list[float]:
    """Round axis values that cover ``low`` to ``high``, about ``count`` steps."""
    if high <= low:
        high = low + 1
    rough = (high - low) / count
    size = 10.0 ** len(str(int(rough))) / 10 if rough >= 1 else 0.1
    while size > rough:
        size /= 10
    step = next(size * part for part in (1, 2, 2.5, 5, 10) if size * part >= rough * 0.999)
    first = step * int(low // step)
    ticks = [first]
    while ticks[-1] < high - step * 1e-6:
        ticks.append(ticks[-1] + step)
    return ticks


def short_number(value: float) -> str:
    """An axis label: ``950``, ``2.5k`` or ``12k``."""
    return f"{value / 1000:.3g}k" if abs(value) >= 1000 else f"{value:.4g}"


class _Chart(Widget):
    """The plot area, the texts and the tapped mark, shared by the bar and the line chart."""

    def __init__(self, height: float = 170, **kwargs):
        ensure_fonts()
        super().__init__(size_hint_y=None, height=dp(height), **kwargs)
        self.selected: int | None = None
        self._draw = Clock.create_trigger(self._draw_now, -1)  # Once per frame, after the layout.
        self.bind(pos=self._draw, size=self._draw)

    def _text(self, text: str, x: float, y: float, align: str = "center", color=theme.TEXT_SECONDARY,
              font: str = theme.FONT) -> tuple[float, float]:
        """Draw a small text with its middle at ``y`` and return its size."""
        made = CoreLabel(text=text, font_name=font, font_size=min(theme.font_px(12), dp(17)))
        made.refresh()
        width, height = made.texture.size
        left = {"left": x, "center": x - width / 2, "right": x - width}[align]
        left = max(self.x, min(self.x + self.width - width, left))
        Color(*color)
        Rectangle(texture=made.texture, pos=(round(left), round(y - height / 2)), size=(width, height))
        return width, height

    def _grid(self, ticks: Sequence[float]) -> None:
        """Set the plot area and draw its horizontal lines with the axis values."""
        self._low, self._high = ticks[0], ticks[-1]
        self.left, self.right_edge = self.x + dp(38), self.x + self.width - dp(6)
        self.bottom, self.top_edge = self.y + dp(24), self.y + self.height - dp(30)
        for tick in ticks:
            y = self._height_of(tick)
            Color(*(theme.OUTLINE if tick == 0 else theme.DIVIDER))
            Rectangle(pos=(self.left, y), size=(self.right_edge - self.left, 1))
            self._text(short_number(tick), self.left - dp(7), y, "right")

    def _height_of(self, value: float) -> float:
        return self.bottom + (self.top_edge - self.bottom) * (value - self._low) / ((self._high - self._low) or 1)

    def _tooltip(self, text: str, x: float) -> None:
        made = CoreLabel(text=text, font_name=theme.FONT_STRONG, font_size=min(theme.font_px(12), dp(17)))
        made.refresh()
        width, height = made.texture.width + dp(16), made.texture.height + dp(6)
        left = max(self.x, min(self.x + self.width - width, x - width / 2))
        Color(*theme.SURFACE_PRESSED)
        RoundedRectangle(pos=(left, self.y + self.height - height), size=(width, height), radius=[dp(8)])
        Color(1, 1, 1, 1)
        Color(*theme.TEXT_PRIMARY)
        Rectangle(texture=made.texture, pos=(round(left + dp(8)), round(self.y + self.height - height + dp(3))),
                  size=made.texture.size)

    def _nearest(self, x: float) -> int | None:
        raise NotImplementedError

    def on_touch_down(self, touch) -> bool:
        if self.collide_point(*touch.pos):
            self._start = touch.pos
        return super().on_touch_down(touch)

    def on_touch_up(self, touch) -> bool:
        # A scroll that starts on the chart must not select a mark.
        start, self._start = getattr(self, "_start", None), None
        if start and self.collide_point(*touch.pos) and abs(touch.y - start[1]) < dp(12):
            found = self._nearest(touch.x)
            self.selected = None if found == self.selected else found
            self._draw()
        return super().on_touch_up(touch)

    def _draw_now(self, *_args) -> None:
        self.canvas.clear()
        if self.width > dp(80):
            with self.canvas:
                self.draw()

    def draw(self) -> None:
        raise NotImplementedError


class BarChart(_Chart):
    """One bar for each (name, value, tooltip). The last one is now, so it has the accent color."""

    def __init__(self, bars: Sequence[tuple[str, float, str]] = (), **kwargs):
        super().__init__(**kwargs)
        self.bars = list(bars)

    def show(self, bars: Sequence[tuple[str, float, str]]) -> None:
        self.bars, self.selected = list(bars), None
        self._draw()

    def _nearest(self, x: float) -> int | None:
        if not self.bars or not self.left <= x <= self.right_edge:
            return None
        return min(len(self.bars) - 1, int((x - self.left) / (self.right_edge - self.left) * len(self.bars)))

    def draw(self) -> None:
        self._grid(nice_ticks(0, max((value for _, value, _ in self.bars), default=0) or 4))
        if not self.bars:
            return
        slot = (self.right_edge - self.left) / len(self.bars)
        width = min(dp(24), slot * 0.56)
        every = 1 if slot > theme.font_px(12) * 3.2 else 2
        for index, (name, value, _) in enumerate(self.bars):
            middle = self.left + slot * (index + 0.5)
            height = self._height_of(value) - self.bottom
            last = index == len(self.bars) - 1
            if value:
                Color(*theme.PRIMARY[:3], 1 if last or index == self.selected else 0.55)
                round_part = min(dp(4), height)
                RoundedRectangle(pos=(middle - width / 2, self.bottom), size=(width, height),
                                 radius=[round_part, round_part, 0, 0])
            if (len(self.bars) - 1 - index) % every == 0:
                self._text(name, middle, self.y + dp(10), color=theme.TEXT_PRIMARY if last else theme.TEXT_SECONDARY)
        if self.selected is not None:
            self._tooltip(self.bars[self.selected][2], self.left + slot * (self.selected + 0.5))


class LineChart(_Chart):
    """A line through (day, value) points, placed by date. ``describe`` gives the tooltip of a point."""

    def __init__(self, points: Sequence[tuple[str, float]] = (), describe: Callable[[int], str] | None = None,
                 **kwargs):
        super().__init__(**kwargs)
        self.show(points, describe)

    def show(self, points: Sequence[tuple[str, float]], describe: Callable[[int], str] | None = None) -> None:
        self.points, self.selected = list(points), None
        self._describe = describe or (lambda index: f"{self.points[index][1]:g}")
        self._draw()

    def _places(self) -> list[tuple[float, float]]:
        days = [date.fromisoformat(day).toordinal() for day, _ in self.points]
        first, last = days[0], days[-1]
        room = self.right_edge - self.left - dp(20)
        return [(self.left + dp(10) + (room * (day - first) / (last - first) if last > first else room / 2),
                 self._height_of(value)) for day, (_, value) in zip(days, self.points)]

    def _nearest(self, x: float) -> int | None:
        if not self.points:
            return None
        places = self._places()
        return min(range(len(places)), key=lambda index: abs(places[index][0] - x))

    def draw(self) -> None:
        if not self.points:
            self._grid(nice_ticks(0, 4))
            return
        values = [value for _, value in self.points]
        margin = (max(values) - min(values)) * 0.15 or max(1.0, max(values) * 0.05)
        self._grid(nice_ticks(max(0.0, min(values) - margin), max(values) + margin))
        places = self._places()
        if self.selected is not None:
            Color(*theme.OUTLINE)
            Rectangle(pos=(places[self.selected][0], self.bottom), size=(1, self.top_edge - self.bottom))
        Color(*theme.PRIMARY)
        if len(places) > 1:
            Line(points=[number for place in places for number in place], width=dp(1.1), joint="round", cap="round")
        marked = range(len(places)) if len(places) <= 12 else (len(places) - 1,)
        for index in {*marked, *([self.selected] if self.selected is not None else [])}:
            x, y = places[index]
            size = dp(11 if index == self.selected else 8)
            Color(*theme.SURFACE)  # A ring that keeps close points apart.
            Ellipse(pos=(x - size / 2 - dp(2), y - size / 2 - dp(2)), size=(size + dp(4), size + dp(4)))
            Color(*theme.PRIMARY)
            Ellipse(pos=(x - size / 2, y - size / 2), size=(size, size))
        first, last = (date.fromisoformat(self.points[index][0]) for index in (0, -1))
        if last > first:
            self._text(f"{first.day} {first:%b}", places[0][0], self.y + dp(10))
        self._text(f"{last.day} {last:%b}", places[-1][0], self.y + dp(10), color=theme.TEXT_PRIMARY)
        index = self.selected if self.selected is not None else len(places) - 1
        self._tooltip(self._describe(index), places[index][0])


def value_bars(items: Sequence[tuple[str, float, str]], color=theme.PRIMARY, most: float | None = None) -> Widget:
    """Horizontal bars with a name and a value, for example the sets of every muscle group."""
    top = most or max((value for _, value, _ in items), default=0) or 1
    return column(*(
        column(row(label(name, theme.TEXT_PRIMARY), label(text, theme.TEXT_SECONDARY, halign="right"), spacing=8),
               LevelBar(value / top, color, height=8), spacing=5)
        for name, value, text in items
    ), spacing=12)
