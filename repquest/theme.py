"""Colors, type styles and fonts shared by every screen: a charcoal gym look with a volt-lime accent."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


def rgba(hex_color: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    value = hex_color.lstrip("#")
    red, green, blue = (int(value[i : i + 2], 16) / 255 for i in (0, 2, 4))
    return (red, green, blue, alpha)


CLEAR = (0, 0, 0, 0)
BACKGROUND = rgba("#0F1014")
SURFACE = rgba("#1A1C23")  # Cards
SURFACE_VARIANT = rgba("#262932")  # Fields, second buttons and pressed rows
SURFACE_PRESSED = rgba("#343845")
DIVIDER = rgba("#2E323D")
OUTLINE = rgba("#4A4F5E")
TEXT_PRIMARY = rgba("#F5F6F8")
TEXT_BODY = rgba("#D5D8DF")
TEXT_SECONDARY = rgba("#9BA1B0")
PRIMARY = rgba("#C8F135")
PRIMARY_PRESSED = rgba("#A9CF1E")
PRIMARY_SOFT = rgba("#C8F135", 0.14)
ON_PRIMARY = rgba("#12140A")  # Text on the lime accent
PROGRESSION = rgba("#8F7BFF")  # XP and levels only
PROGRESSION_SOFT = rgba("#8F7BFF", 0.18)
SUCCESS = rgba("#4ADE80")
WARNING = rgba("#FFB020")
DANGER = rgba("#FF6B6B")

RADIUS = 18  # Cards, dp
RADIUS_SMALL = 12  # Buttons and fields, dp

FONT = "Barlow"
FONT_STRONG = "BarlowSemiBold"
FONT_DISPLAY = "BarlowSemiCondensed"
FONT_ICONS = "MaterialIcons"

_FONT_FOLDER = Path(__file__).resolve().parent.parent / "assets" / "fonts"
_FONT_FILES = {
    FONT: ("Barlow-Medium.ttf", "Barlow-Bold.ttf"),
    FONT_STRONG: ("Barlow-SemiBold.ttf", "Barlow-Bold.ttf"),
    FONT_DISPLAY: ("BarlowSemiCondensed-Bold.ttf", "BarlowSemiCondensed-Bold.ttf"),
    FONT_ICONS: ("MaterialIcons-Regular.ttf", "MaterialIcons-Regular.ttf"),
}


@dataclass(frozen=True)
class TextStyle:
    """A text style: font size and line height in sp, and the font."""

    size: float
    line_height: float
    font: str = FONT


HERO_NUMBER = TextStyle(44, 48, FONT_DISPLAY)
NUMBER = TextStyle(28, 32, FONT_DISPLAY)
HEADLINE = TextStyle(28, 34, FONT_DISPLAY)
TITLE = TextStyle(19, 25, FONT_STRONG)
BODY = TextStyle(16, 23)
BUTTON = TextStyle(16, 22, FONT_STRONG)
LABEL = TextStyle(14, 20)
CAPTION = TextStyle(12, 16, FONT_STRONG)

# Android 14 and newer scale large text less than small text when the phone's font size is above 100%. These are the
# platform's conversion points (sp to dp) for each font scale; Kivy alone would scale every size linearly.
_FROM_SP = (8, 10, 12, 14, 18, 20, 24, 30, 100)
_TO_DP = {
    1.0: _FROM_SP,
    1.15: (9.2, 11.5, 13.8, 16.4, 19.8, 21.8, 25.2, 30, 100),
    1.3: (10.4, 13, 15.6, 18.8, 21.6, 23.6, 26.4, 30, 100),
    1.5: (12, 15, 18, 22, 24, 26, 28, 30, 100),
    1.8: (14.4, 18, 21.6, 24.4, 27.6, 30.8, 32.8, 34.8, 100),
    2.0: (16, 20, 24, 26, 30, 34, 36, 38, 100),
}
_MIN_NON_LINEAR_SCALE = 1.03


def _lerp(x: float, xs, ys) -> float:
    if x <= xs[0]:
        return x * ys[0] / xs[0]
    for (x0, x1), (y0, y1) in zip(zip(xs, xs[1:]), zip(ys, ys[1:])):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return x * ys[-1] / xs[-1]


def sp_to_dp(value: float, font_scale: float) -> float:
    """Converts ``value`` sp to dp at ``font_scale`` the way Android 14+ does."""
    if font_scale < _MIN_NON_LINEAR_SCALE:
        return value * font_scale
    scales = sorted(_TO_DP)
    if font_scale >= scales[-1]:
        return _lerp(value, _FROM_SP, _TO_DP[scales[-1]]) * font_scale / scales[-1]
    low = max(scale for scale in scales if scale <= font_scale)
    high = min(scale for scale in scales if scale > font_scale)
    at_low, at_high = _lerp(value, _FROM_SP, _TO_DP[low]), _lerp(value, _FROM_SP, _TO_DP[high])
    return at_low + (at_high - at_low) * (font_scale - low) / (high - low)


def font_px(value: float) -> float:
    """``value`` sp in pixels for the current screen density and font scale."""
    from kivy.metrics import Metrics, dp

    return dp(sp_to_dp(value, Metrics.fontscale))


def register_fonts() -> None:
    """Register the bundled fonts with Kivy. Safe to call again."""
    from kivy.core.text import LabelBase

    for name, (regular, bold) in _FONT_FILES.items():
        LabelBase.register(name, str(_FONT_FOLDER / regular), fn_bold=str(_FONT_FOLDER / bold))
