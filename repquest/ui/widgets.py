"""Building blocks shared by every screen: text, icons, cards, buttons, rows, page layouts, dialogs and the tab bar."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from kivy.app import App
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, RoundedRectangle
from kivy.metrics import Metrics, dp
from kivy.properties import BooleanProperty, StringProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

from repquest import theme
from repquest.navigation import TABS

_line_ratios: dict[str, float] = {}


def ensure_fonts() -> None:
    """Register the fonts once and measure their natural line heights."""
    if _line_ratios:
        return
    theme.register_fonts()
    for font in (theme.FONT, theme.FONT_STRONG, theme.FONT_DISPLAY):
        probe = CoreLabel(text="Ag", font_name=font, font_size=100)
        probe.refresh()
        _line_ratios[font] = probe.texture.height / 100


def _line_height(style: theme.TextStyle) -> float:
    return max(1.0, theme.font_px(style.line_height) / (theme.font_px(style.size) * _line_ratios[style.font]))


# --------------------------------------------------------------------------------------------------------------------
# Text and icons


class Text(Label):
    """Text in one of the theme styles. With ``wrap`` it fills its width and grows to fit; otherwise it sizes itself.

    Color markup is on, so names typed by a person must go through ``escape_markup``.
    """

    def __init__(self, text: str = "", style: theme.TextStyle = theme.BODY, color=theme.TEXT_BODY, wrap: bool = True,
                 **kwargs):
        ensure_fonts()
        kwargs.setdefault("markup", True)
        kwargs.setdefault("halign", "left")
        kwargs.setdefault("valign", "middle")
        super().__init__(text=text, font_name=style.font, font_size=theme.font_px(style.size),
                         line_height=_line_height(style), color=color, **kwargs)
        self._full_size = self.font_size
        if wrap:
            self.size_hint_y = None
            self.bind(width=self._wrap_to_width, texture_size=self._fit_height, text=self._fit_longest_word)
        else:
            self.size_hint = (None, None)
            self.bind(texture_size=self.setter("size"))
            self.texture_update()

    def _wrap_to_width(self, *_args) -> None:
        self._fit_longest_word()
        self.text_size = (self.width, None)

    def _fit_longest_word(self, *_args) -> None:
        """Make the text smaller when a word is wider than its place, because Kivy would break the word."""
        word = max(self.text.replace("-", "- ").split(), key=len, default="")
        size = self._full_size
        if self.width > 1 and len(word) * size * 0.75 > self.width and "[" not in word:
            probe = CoreLabel(font_name=self.font_name, font_size=size)
            size = min(size, size * (self.width - 1) / max(1, probe.get_extents(word)[0]))
        if abs(size - self.font_size) > 0.1:
            self.font_size = size

    def _fit_height(self, *_args) -> None:
        self.height = self.texture_size[1]


def headline(text: str, **kwargs) -> Text:
    return Text(text, theme.HEADLINE, theme.TEXT_PRIMARY, **kwargs)


def title(text: str, color=theme.TEXT_PRIMARY, **kwargs) -> Text:
    return Text(text, theme.TITLE, color, **kwargs)


def body(text: str, color=theme.TEXT_BODY, **kwargs) -> Text:
    return Text(text, theme.BODY, color, **kwargs)


def label(text: str, color=theme.TEXT_BODY, **kwargs) -> Text:
    return Text(text, theme.LABEL, color, **kwargs)


def caption(text: str, color=theme.TEXT_SECONDARY, **kwargs) -> Text:
    return Text(text, theme.CAPTION, color, **kwargs)


ICONS = {
    "add": 0xE145, "back": 0xE5C4, "bolt": 0xEA0B, "calendar": 0xEBCC, "chart": 0xE26B, "check": 0xE5CA,
    "chevron_left": 0xE5CB, "chevron_right": 0xE5CC, "close": 0xE5CD, "delete": 0xE872, "edit": 0xE3C9,
    "trophy": 0xEA23, "expand": 0xE5CF, "dumbbell": 0xEB43, "flag": 0xE153, "group": 0xE7EF, "history": 0xE889,
    "today": 0xE88A, "insights": 0xF092, "leaderboard": 0xF20C, "list": 0xE0EE, "fire": 0xEF55, "lock": 0xE897,
    "medal": 0xEA3F, "weight": 0xF039, "palette": 0xE40A, "person": 0xE7FD, "person_add": 0xE7FE, "play": 0xE037,
    "remove": 0xE15B, "search": 0xE8B6, "settings": 0xE8B8, "star": 0xE838, "swap": 0xE8D4, "timer": 0xE425,
    "up": 0xE8E5,
}


class Icon(Label):
    """One icon of the bundled icon font in a square box. Icons do not grow with the font scale of the phone."""

    def __init__(self, name: str, size: float = 24, color=theme.TEXT_SECONDARY, **kwargs):
        ensure_fonts()
        super().__init__(text=chr(ICONS[name]), font_name=theme.FONT_ICONS, font_size=dp(size), color=color,
                         size_hint=(None, None), size=(dp(size), dp(size)), **kwargs)
        self.name = name

    def show(self, name: str) -> None:
        self.name = name
        self.text = chr(ICONS[name])


# --------------------------------------------------------------------------------------------------------------------
# Layout helpers


def column(*widgets: Widget, spacing: float = 4, **kwargs) -> BoxLayout:
    """A column that grows to fit its widgets."""
    kwargs.setdefault("height", 0)
    box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(spacing), **kwargs)
    box.bind(minimum_height=box.setter("height"))
    for widget in widgets:
        box.add_widget(widget)
    return box


def row(*widgets: Widget, spacing: float = 12, align: str = "center_y", **kwargs) -> BoxLayout:
    """Widgets side by side, as tall as the tallest one."""
    kwargs.setdefault("height", 0)
    box = BoxLayout(size_hint_y=None, spacing=dp(spacing), **kwargs)
    box.bind(minimum_height=box.setter("height"))
    for widget in widgets:
        widget.pos_hint = {"top": 1} if align == "top" else {"center_y": 0.5}
        box.add_widget(widget)
    return box


def rebuild(container: Widget, widgets: Sequence[Widget]) -> None:
    """Replace the children of ``container`` with ``widgets``, in order."""
    container.clear_widgets()
    for widget in widgets:
        container.add_widget(widget)


def spacer(height: float = 8) -> Widget:
    return Widget(size_hint_y=None, height=dp(height))


def bullet_list(items: Sequence[str]) -> BoxLayout:
    """One row per item, with wrapped lines indented under the text."""
    return column(*(row(Text("·", theme.BODY, theme.TEXT_SECONDARY, size_hint_x=None, width=theme.font_px(16)),
                        body(item), spacing=4, align="top") for item in items))


def count_text(number: int, word: str) -> str:
    return f"{number:,} {word}" + ("" if number == 1 else "s")


# --------------------------------------------------------------------------------------------------------------------
# Surfaces


class Surface:
    """Mixin that paints a rounded fill, with an optional border, behind the widget."""

    def init_surface(self, fill, border=None, border_width: float = 1, radius: float = theme.RADIUS) -> None:
        with self.canvas.before:
            self._border_color = Color(*(border or theme.CLEAR))
            self._border_rect = RoundedRectangle()
            self._fill_color = Color(*fill)
            self._fill_rect = RoundedRectangle()
        self._border_width = dp(border_width) if border else 0
        self._radius = dp(radius)
        self.bind(pos=self._redraw_surface, size=self._redraw_surface)

    def set_surface(self, fill=None, border=None, border_width: float | None = None) -> None:
        if fill is not None:
            self._fill_color.rgba = fill
        if border is not None:
            self._border_color.rgba = border
        if border_width is not None:
            self._border_width = dp(border_width)
        self._redraw_surface()

    def _redraw_surface(self, *_args) -> None:
        b = self._border_width
        radius = min(self._radius, self.width / 2, self.height / 2)
        self._border_rect.pos, self._border_rect.size = self.pos, (self.size if b else (0, 0))
        self._border_rect.radius = [radius]
        self._fill_rect.pos = (self.x + b, self.y + b)
        self._fill_rect.size = (max(0, self.width - 2 * b), max(0, self.height - 2 * b))
        self._fill_rect.radius = [max(0, radius - b)]


class Panel(Surface, BoxLayout):
    """A rounded card that grows to fit its children."""

    def __init__(self, *widgets: Widget, fill=theme.SURFACE, border=None, radius: float = theme.RADIUS, **kwargs):
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("padding", dp(16))
        kwargs.setdefault("spacing", dp(10))
        super().__init__(size_hint_y=None, height=0, **kwargs)
        self.bind(minimum_height=self.setter("height"))
        self.init_surface(fill, border, radius=radius)
        for widget in widgets:
            self.add_widget(widget)


class Press(ButtonBehavior):
    """A button that shows its pressed fill. The widget must also be a ``Surface``."""

    def init_press(self, on_release: Callable[[], None] | None, normal, pressed) -> None:
        self._normal, self._pressed = normal, pressed
        self.bind(state=lambda *_: self.set_surface(fill=self._pressed if self.state == "down" else self._normal))
        if on_release is not None:
            self.bind(on_release=lambda *_: on_release())


class Card(Press, Panel):
    """A panel that can be tapped."""

    def __init__(self, *widgets: Widget, on_release: Callable[[], None] | None = None, **kwargs):
        super().__init__(**kwargs)
        for widget in widgets:
            self.add_widget(widget)
        self.init_press(on_release, kwargs.get("fill", theme.SURFACE), theme.SURFACE_VARIANT)


class Divider(Surface, Widget):
    def __init__(self, color=theme.DIVIDER, **kwargs):
        super().__init__(size_hint_y=None, height=dp(1), **kwargs)
        self.init_surface(color, radius=0)


class Badge(Surface, BoxLayout):
    """A small rounded tag, such as a muscle group or ``+90 XP``."""

    def __init__(self, text: str, color=theme.TEXT_SECONDARY, fill=theme.SURFACE_VARIANT, icon: str | None = None,
                 **kwargs):
        super().__init__(size_hint=(None, None), padding=(dp(9), dp(4)), spacing=dp(4), **kwargs)
        self.init_surface(fill, radius=99)
        if icon:
            self.add_widget(Icon(icon, 14, color, pos_hint={"center_y": 0.5}))
        self.label = caption(text, color, wrap=False, pos_hint={"center_y": 0.5})
        self.add_widget(self.label)
        self.bind(minimum_width=self.setter("width"), minimum_height=self.setter("height"))

    @property
    def text(self) -> str:
        return self.label.text


class IconTile(Surface, FloatLayout):
    """A round tile with an icon, used at the start of rows."""

    def __init__(self, icon: str, color=theme.PRIMARY, fill=theme.SURFACE_VARIANT, size: float = 42, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(size), dp(size)), **kwargs)
        self.init_surface(fill, radius=size / 3)
        self.icon = Icon(icon, size * 0.55, color, pos_hint={"center_x": 0.5, "center_y": 0.5})
        self.add_widget(self.icon)


class LevelBar(Surface, Widget):
    """A rounded bar. ``fraction`` runs from 0 to 1 and can be animated."""

    def __init__(self, fraction: float = 0, color=theme.PROGRESSION, height: float = 10, track=theme.SURFACE_VARIANT,
                 **kwargs):
        super().__init__(size_hint_y=None, height=dp(height), **kwargs)
        self.init_surface(track, radius=99)
        with self.canvas:
            self._bar_color = Color(*color)
            self._bar = RoundedRectangle()
        self._fraction = 0.0
        self.bind(pos=self._draw_bar, size=self._draw_bar)
        self.fraction = fraction

    @property
    def fraction(self) -> float:
        return self._fraction

    @fraction.setter
    def fraction(self, value: float) -> None:
        self._fraction = max(0.0, min(1.0, value))
        self._draw_bar()

    def _draw_bar(self, *_args) -> None:
        width = max(self.height, self.width * self._fraction) if self._fraction else 0
        self._bar.pos, self._bar.size = self.pos, (width, self.height)
        self._bar.radius = [min(width, self.height) / 2]


# --------------------------------------------------------------------------------------------------------------------
# Buttons


class QuestButton(Press, Surface, BoxLayout):
    """The filled accent button (``primary``), a quiet gray button or a red ``danger`` button. At least 50dp tall."""

    def __init__(self, text: str, primary: bool = False, on_release: Callable[[], None] | None = None,
                 icon: str | None = None, danger: bool = False, **kwargs):
        super().__init__(size_hint_y=None, padding=(dp(14), dp(12)), spacing=dp(6), **kwargs)
        self.init_surface(theme.SURFACE_VARIANT, radius=theme.RADIUS_SMALL + 2)
        self.danger = danger
        self.label = Text(text, theme.BUTTON, halign="center", pos_hint={"center_y": 0.5})
        self.icon = Icon(icon, 22, pos_hint={"center_y": 0.5}) if icon else None
        if self.icon:  # The icon and the text stay together in the middle.
            self.label.size_hint_x = None
            self.bind(width=self._fit_label)
            self.label.bind(text=self._fit_label)
            self._left, self._right = Widget(), Widget()
            for widget in (self._left, self.icon, self.label, self._right):
                self.add_widget(widget)
        else:
            self.add_widget(self.label)
        self.init_press(on_release, theme.SURFACE_VARIANT, theme.SURFACE_PRESSED)
        self.set_primary(primary)
        self.label.bind(height=self._fit)
        self._fit()

    def set_primary(self, primary: bool) -> None:
        """Show the button filled with the accent color (True) or quiet."""
        self.primary = primary
        self._normal = theme.PRIMARY if primary else theme.SURFACE_VARIANT
        self._pressed = theme.PRIMARY_PRESSED if primary else theme.SURFACE_PRESSED
        self.label.color = theme.ON_PRIMARY if primary else theme.DANGER if self.danger else theme.TEXT_PRIMARY
        if self.icon:
            self.icon.color = self.label.color
        self.set_surface(fill=self._normal)

    @property
    def text(self) -> str:
        return self.label.text

    def _fit_label(self, *_args) -> None:
        room = self.width - self.padding[0] * 2 - self.icon.width - self.spacing * 3
        self.label.text_size = (None, None)
        self.label.texture_update()
        self.label.width = max(1, min(room, self.label.texture_size[0] + dp(2)))
        self.label.text_size = (self.label.width, None)

    def _fit(self, *_args) -> None:
        self.height = max(dp(50), self.label.height + dp(24))


class TextButton(ButtonBehavior, BoxLayout):
    """A text action without a fill."""

    def __init__(self, text: str, on_release: Callable[[], None] | None = None, icon: str | None = None,
                 color=theme.PRIMARY, **kwargs):
        super().__init__(size_hint=(None, None), padding=(dp(8), dp(6)), spacing=dp(4), **kwargs)
        if icon:
            self.add_widget(Icon(icon, 20, color, pos_hint={"center_y": 0.5}))
        self.label = Text(text, theme.BUTTON, color, wrap=False, pos_hint={"center_y": 0.5})
        self.add_widget(self.label)
        self.bind(minimum_width=self.setter("width"), minimum_height=self._fit)
        self._fit()
        if on_release is not None:
            self.bind(on_release=lambda *_: on_release())

    @property
    def text(self) -> str:
        return self.label.text

    def _fit(self, *_args) -> None:
        self.height = max(dp(44), self.minimum_height)


class IconButton(Press, Surface, FloatLayout):
    """A round touch target with an icon."""

    def __init__(self, icon: str, on_release: Callable[[], None] | None = None, color=theme.TEXT_PRIMARY,
                 fill=theme.CLEAR, size: float = 44, icon_size: float = 24, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(size), dp(size)), **kwargs)
        self.init_surface(fill, radius=99)
        self.icon = Icon(icon, icon_size, color, pos_hint={"center_x": 0.5, "center_y": 0.5})
        self.add_widget(self.icon)
        self.init_press(on_release, fill, theme.SURFACE_PRESSED)


class ListRow(Press, Surface, BoxLayout):
    """A row with an icon tile, a title, an optional line under it and a chevron or another widget at the end."""

    def __init__(self, text: str, on_release: Callable[[], None] | None = None, detail: str = "",
                 icon: str | None = None, trailing: Widget | None = None, fill=theme.SURFACE, chevron: bool = True,
                 icon_color=theme.PRIMARY, **kwargs):
        super().__init__(size_hint_y=None, height=dp(64), padding=(dp(14), dp(11)), spacing=dp(12), **kwargs)
        self.init_surface(fill)
        if icon:
            self.add_widget(IconTile(icon, icon_color, pos_hint={"center_y": 0.5}))
        self.label = Text(text, theme.BUTTON, theme.TEXT_PRIMARY)
        texts = column(self.label, spacing=1, pos_hint={"center_y": 0.5})
        self.detail = label(detail, theme.TEXT_SECONDARY) if detail else None
        if self.detail:
            texts.add_widget(self.detail)
        self.add_widget(texts)
        if trailing is not None:
            trailing.pos_hint = {"center_y": 0.5}
            self.add_widget(trailing)
        elif chevron:
            self.add_widget(Icon("chevron_right", 22, pos_hint={"center_y": 0.5}))
        self.bind(minimum_height=lambda *_: setattr(self, "height", max(dp(64), self.minimum_height)))
        self.init_press(on_release, fill, theme.SURFACE_VARIANT)

    @property
    def text(self) -> str:
        return self.label.text


class Chip(Press, Surface, BoxLayout):
    """A small choice that is on or off."""

    def __init__(self, text: str, on_release: Callable[[], None] | None = None, **kwargs):
        super().__init__(size_hint=(None, None), padding=(dp(14), dp(8)), **kwargs)
        self.init_surface(theme.SURFACE_VARIANT, radius=99)
        self.label = Text(text, theme.LABEL, wrap=False, pos_hint={"center_y": 0.5})
        self.add_widget(self.label)
        self.bind(minimum_width=self.setter("width"), minimum_height=self._fit)
        self._fit()
        self.init_press(on_release, theme.SURFACE_VARIANT, theme.SURFACE_PRESSED)
        self.set_on(False)

    @property
    def text(self) -> str:
        return self.label.text

    def _fit(self, *_args) -> None:
        self.height = max(dp(38), self.minimum_height)

    def set_on(self, on: bool) -> None:
        self.on = on
        self._normal = theme.PRIMARY if on else theme.SURFACE_VARIANT
        self.label.color = theme.ON_PRIMARY if on else theme.TEXT_BODY
        self.set_surface(fill=self._normal)


class Pill(Surface, Widget):
    """A plain rounded shape, for example the handle of a list."""

    def __init__(self, color, **kwargs):
        super().__init__(size_hint=(None, None), **kwargs)
        self.init_surface(color, radius=99)


class Dot(Widget):
    def __init__(self, color, size: float = 8, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(size), dp(size)), **kwargs)
        with self.canvas:
            self.color = Color(*color)
            self._ellipse = Ellipse(size=self.size)
        self.bind(pos=lambda *_: setattr(self._ellipse, "pos", self.pos))


# --------------------------------------------------------------------------------------------------------------------
# Facts and levels


class StatTile(Panel):
    """One number with its meaning."""

    def __init__(self, value: str, meaning: str, icon: str | None = None, color=theme.TEXT_PRIMARY, **kwargs):
        kwargs.setdefault("padding", (dp(14), dp(12)))
        super().__init__(spacing=dp(2), **kwargs)
        self.value = Text(value, theme.NUMBER, color)
        if icon:
            self.add_widget(row(Icon(icon, 22, color), self.value, spacing=6))
        else:
            self.add_widget(self.value)
        self.add_widget(caption(meaning))


def tile_grid(tiles: Sequence[Widget], cols: int = 2) -> GridLayout:
    """Equal tiles in columns. With very large text they go under each other."""
    grid = GridLayout(cols=cols if Metrics.fontscale < 1.6 else 1, size_hint_y=None, height=0, spacing=dp(10))
    grid.bind(minimum_height=grid.setter("height"))
    for tile in tiles:
        grid.add_widget(tile)
    return grid


class XpBar(BoxLayout):
    """The way to the next game level."""

    def __init__(self, level: int, xp_into_level: int, xp_for_next_level: int, **kwargs):
        super().__init__(orientation="vertical", size_hint_y=None, height=0, spacing=dp(6), **kwargs)
        self.bar = LevelBar(xp_into_level / xp_for_next_level)
        self.add_widget(self.bar)
        self.text = caption(f"{xp_into_level:,} / {xp_for_next_level:,} XP to level {level + 1}")
        self.add_widget(self.text)
        self.bind(minimum_height=self.setter("height"))


# --------------------------------------------------------------------------------------------------------------------
# Page layouts


class TopBar(BoxLayout):
    """A child screen's header: a Back arrow, the title, an optional line under it and actions at the right."""

    def __init__(self, title_text: str, on_back: Callable[[], None], subtitle: str | None = None,
                 actions: Sequence[Widget] = (), **kwargs):
        super().__init__(size_hint_y=None, height=dp(52), padding=(dp(6), dp(6), dp(8), dp(6)), spacing=dp(2), **kwargs)
        self.back_button = IconButton("back", on_back, pos_hint={"center_y": 0.5})
        self.add_widget(self.back_button)
        self.title_label = Text(title_text, theme.TITLE, theme.TEXT_PRIMARY)
        texts = column(self.title_label, spacing=0, pos_hint={"center_y": 0.5})
        self.subtitle_label = None
        if subtitle is not None:
            self.subtitle_label = label(subtitle, theme.TEXT_SECONDARY)
            texts.add_widget(self.subtitle_label)
        self.add_widget(texts)
        for action in actions:
            action.pos_hint = {"center_y": 0.5}
            self.add_widget(action)
        self.bind(minimum_height=lambda *_: setattr(self, "height", max(dp(52), self.minimum_height)))


def scroll_column(padding, spacing: float = 12) -> tuple[ScrollView, BoxLayout]:
    scroll = ScrollView(do_scroll_x=False, bar_width=dp(3), bar_color=theme.OUTLINE, bar_inactive_color=theme.CLEAR)
    content = BoxLayout(orientation="vertical", size_hint_y=None, height=0, padding=padding, spacing=dp(spacing))
    content.bind(minimum_height=content.setter("height"))
    scroll.add_widget(content)
    return scroll, content


def tab_page(page_title: str | None = None, action: Widget | None = None) -> tuple[Widget, BoxLayout]:
    """A tab's root screen: one scrolling column, headed by ``page_title`` and an optional action at the right."""
    scroll, content = scroll_column((dp(16), dp(14), dp(16), dp(24)))
    if page_title:
        content.add_widget(row(headline(page_title), *([action] if action else [])))
    return scroll, content


def child_page(page_title: str, on_back: Callable[[], None] | None = None, subtitle: str | None = None,
               actions: Sequence[Widget] = ()) -> tuple[Widget, BoxLayout, TopBar]:
    """A screen opened from a tab: a fixed top bar, then a scrolling column. Returns (root, body, bar)."""
    if on_back is None:
        def on_back() -> None:
            App.get_running_app().go_back()
    root = BoxLayout(orientation="vertical")
    bar = TopBar(page_title, on_back, subtitle, actions)
    root.add_widget(bar)
    scroll, content = scroll_column((dp(16), dp(6), dp(16), dp(24)))
    root.add_widget(scroll)
    return root, content, bar


def section(text: str, action: Widget | None = None) -> BoxLayout:
    """The heading of a group of cards."""
    return row(title(text), *([action] if action else []), padding=(dp(2), dp(8), 0, 0))


def empty_state(icon: str, text: str, detail: str = "", *actions: Widget) -> Panel:
    """What a list shows before it has something in it."""
    middle = BoxLayout(size_hint_y=None, height=dp(52))
    for widget in (Widget(), IconTile(icon, theme.TEXT_SECONDARY, size=52), Widget()):
        middle.add_widget(widget)
    panel = Panel(middle, title(text, halign="center"), padding=dp(20))
    if detail:
        panel.add_widget(label(detail, theme.TEXT_SECONDARY, halign="center"))
    for action in actions:
        panel.add_widget(action)
    return panel


# --------------------------------------------------------------------------------------------------------------------
# Dialogs


class Dialog(ModalView):
    """A card above a dimmed screen. ``buttons`` are (text, action, kind) with kind primary, plain or danger."""

    def __init__(self, dialog_title: str, *widgets: Widget, buttons: Sequence[tuple] = (), **kwargs):
        super().__init__(size_hint=(None, None), background="", background_color=theme.CLEAR,
                         overlay_color=(0, 0, 0, 0.7), **kwargs)
        self.panel = Panel(title(dialog_title), *widgets, padding=dp(20), spacing=dp(14))
        self.buttons: dict[str, QuestButton] = {}
        actions = column(spacing=8)
        for text, action, kind in buttons:
            button = QuestButton(text, primary=kind == "primary", danger=kind == "danger",
                                 on_release=lambda action=action: self._run(action))
            self.buttons[text] = button
            actions.add_widget(button)
        if buttons:
            self.panel.add_widget(actions)
        self._scroll = ScrollView(do_scroll_x=False, bar_width=dp(3), bar_color=theme.OUTLINE,
                                  bar_inactive_color=theme.CLEAR)
        self._scroll.add_widget(self.panel)
        self.add_widget(self._scroll)
        self.panel.bind(height=self._fit)
        Window.bind(size=self._fit)
        self._fit()

    def on_dismiss(self) -> None:
        Window.unbind(size=self._fit)

    def _fit(self, *_args) -> None:
        self.width = min(Window.width - dp(32), dp(440))
        self.height = min(self.panel.height, Window.height - dp(32))

    def _run(self, action: Callable[[], object] | None) -> None:
        """Run the action and close. An action that returns False keeps the dialog open."""
        if action is None or action() is not False:
            self.dismiss()


def confirm(question: str, detail: str, yes: str, action: Callable[[], object], danger: bool = True) -> Dialog:
    """Ask before something that cannot be undone."""
    dialog = Dialog(question, label(detail), buttons=[(yes, action, "danger" if danger else "primary"),
                                                      ("Cancel", None, "plain")])
    dialog.open()
    return dialog


# --------------------------------------------------------------------------------------------------------------------
# Bottom navigation


class TabItem(ButtonBehavior, BoxLayout):
    selected = BooleanProperty(False)

    def __init__(self, tab_key: str, text: str, icon: str, **kwargs):
        super().__init__(orientation="vertical", size_hint_y=None, height=dp(60), padding=(dp(2), dp(7), dp(2), dp(6)),
                         spacing=dp(3), **kwargs)
        self.tab_key = tab_key
        self.pill = IconTile(icon, size=30, pos_hint={"center_x": 0.5})
        self.pill.width = dp(56)
        self.label = Text(text, theme.CAPTION, theme.TEXT_SECONDARY, halign="center")
        self.add_widget(self.pill)
        self.add_widget(self.label)
        self.bind(selected=self._show_selected, minimum_height=self.setter("height"))
        self._show_selected()

    @property
    def text(self) -> str:
        return self.label.text

    def _show_selected(self, *_args) -> None:
        self.pill.set_surface(fill=theme.PRIMARY if self.selected else theme.CLEAR)
        self.pill.icon.color = theme.ON_PRIMARY if self.selected else theme.TEXT_SECONDARY
        self.label.color = theme.TEXT_PRIMARY if self.selected else theme.TEXT_SECONDARY


class BottomBar(Surface, BoxLayout):
    """The four tabs."""

    selected = StringProperty(TABS[0].key)

    def __init__(self, on_select: Callable[[str], None], **kwargs):
        super().__init__(size_hint_y=None, height=dp(60), **kwargs)
        self.init_surface(theme.SURFACE, radius=0)
        self.items: dict[str, TabItem] = {}
        for tab in TABS:
            item = TabItem(tab.key, tab.label, tab.icon)
            item.bind(on_release=lambda button: on_select(button.tab_key))
            self.items[tab.key] = item
            self.add_widget(item)
        self.bind(minimum_height=self.setter("height"), selected=self._show_selected)
        self._show_selected()

    def _show_selected(self, *_args) -> None:
        for key, item in self.items.items():
            item.selected = key == self.selected
