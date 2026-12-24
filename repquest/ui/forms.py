"""Input widgets: text fields, single choices, a number with - and + and the message line."""

from __future__ import annotations

from collections.abc import Callable, Hashable, Sequence

from kivy.clock import Clock
from kivy.graphics import Color
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.stacklayout import StackLayout
from kivy.uix.textinput import TextInput

from repquest import theme
from repquest.ui.widgets import Chip, IconButton, QuestButton, Surface, Text, ensure_fonts, label


def message_label(color=theme.DANGER) -> Text:
    """A status line that takes no space while it is empty."""
    line = label("", color)
    line.height = 0

    def fit(*_args) -> None:
        # Sized here, because a new text with the same wrapped size as an earlier one gives no texture_size change.
        if line.text:
            line.texture_update()
            line.height = line.texture_size[1]
        else:
            line.height = 0

    line.bind(text=fit, width=fit)
    return line


class FormField(Surface, TextInput):
    """A one-line text field. ``numbers`` opens the number keyboard and selects the old number on a tap."""

    def __init__(self, hint: str = "", numbers: str | None = None, center: bool = False, style=theme.BODY, **kwargs):
        ensure_fonts()
        size = theme.font_px(style.size)
        height = max(dp(48), size * 1.3 + dp(20))
        if numbers:
            kwargs.update(input_filter=numbers, input_type="number")
        super().__init__(
            hint_text=hint, multiline=False, write_tab=False, size_hint_y=None, height=height,
            font_name=style.font, font_size=size, padding=(dp(12), (height - size * 1.22) / 2, dp(12), 0),
            halign="center" if center else "left", background_normal="", background_active="",
            background_disabled_normal="", background_color=theme.CLEAR, foreground_color=theme.TEXT_PRIMARY,
            hint_text_color=theme.TEXT_SECONDARY, cursor_color=theme.PRIMARY,
            selection_color=(*theme.PRIMARY[:3], 0.35), **kwargs,
        )
        self._numbers = bool(numbers)
        self.init_surface(theme.SURFACE_VARIANT, theme.SURFACE_VARIANT, 1.5, theme.RADIUS_SMALL)
        with self.canvas.before:  # The text takes the last color, which is the one of the surface without this.
            self._text_color = Color(*theme.TEXT_SECONDARY)
        self.bind(focus=self._focus_changed, text=self._show_color)
        self._show_color()

    def _show_color(self, *_args) -> None:
        self._text_color.rgba = self.foreground_color if self.text else self.hint_text_color

    def _focus_changed(self, _field, focus: bool) -> None:
        self.set_surface(border=theme.PRIMARY if focus else theme.SURFACE_VARIANT)
        if focus and self._numbers:
            Clock.schedule_once(lambda _dt: self.select_all())


class ChoiceRow(GridLayout):
    """Buttons of equal width of which exactly one is chosen."""

    def __init__(self, options: Sequence[tuple[Hashable, str]], selected: Hashable = None,
                 on_change: Callable[[Hashable], None] | None = None, cols: int | None = None, **kwargs):
        super().__init__(cols=cols or len(options), size_hint_y=None, height=0, spacing=dp(8), **kwargs)
        self._on_change = on_change
        self.buttons: dict[Hashable, QuestButton] = {}
        for value, text in options:
            button = QuestButton(text, on_release=lambda value=value: self.choose(value))
            button.padding = (dp(4), dp(10))
            self.buttons[value] = button
            self.add_widget(button)
        self.bind(minimum_height=self.setter("height"))
        self.show(selected)

    def show(self, value: Hashable) -> None:
        """Mark ``value`` as chosen without calling ``on_change``."""
        self.value = value
        for option, button in self.buttons.items():
            button.set_primary(option == value)

    def choose(self, value: Hashable) -> None:
        self.show(value)
        if self._on_change is not None:
            self._on_change(value)


class _Chips:
    """Chips of which one is chosen. The layouts below add the chips to themselves."""

    def fill(self, options: Sequence[tuple[Hashable, str]], selected: Hashable,
             on_change: Callable[[Hashable], None] | None, box) -> None:
        self._on_change = on_change
        self.chips = {value: Chip(text, lambda value=value: self.choose(value)) for value, text in options}
        for chip in self.chips.values():
            box.add_widget(chip)
        self.show(selected)

    def show(self, value: Hashable) -> None:
        self.value = value
        for option, chip in self.chips.items():
            chip.set_on(option == value)

    def choose(self, value: Hashable) -> None:
        self.show(value)
        if self._on_change is not None:
            self._on_change(value)


class ChipGroup(_Chips, StackLayout):
    """Chips that continue on the next line."""

    def __init__(self, options, selected=None, on_change=None, **kwargs):
        super().__init__(size_hint_y=None, height=0, spacing=dp(8), **kwargs)
        self.bind(minimum_height=self.setter("height"))
        self.fill(options, selected, on_change, self)


class ChipScroll(_Chips, ScrollView):
    """Chips on one line that scrolls to the side."""

    def __init__(self, options, selected=None, on_change=None, **kwargs):
        super().__init__(do_scroll_y=False, size_hint_y=None, height=0, bar_width=0, **kwargs)
        line = BoxLayout(size_hint=(None, None), height=0, spacing=dp(8))
        line.bind(minimum_width=line.setter("width"), minimum_height=line.setter("height"),
                  height=self.setter("height"))
        self.fill(options, selected, on_change, line)
        self.add_widget(line)


class Stepper(BoxLayout):
    """A whole number between a - and a + button."""

    def __init__(self, value: int, minimum: int, maximum: int, step: int = 1, unit: str = "",
                 on_change: Callable[[int], None] | None = None, **kwargs):
        super().__init__(size_hint_y=None, height=dp(48), spacing=dp(4), **kwargs)
        self.minimum, self.maximum, self.step, self.unit = minimum, maximum, step, unit
        self._on_change = None
        self.minus = IconButton("remove", lambda: self.set_value(self.value - step), theme.PRIMARY,
                                theme.SURFACE_VARIANT, pos_hint={"center_y": 0.5})
        self.plus = IconButton("add", lambda: self.set_value(self.value + step), theme.PRIMARY,
                               theme.SURFACE_VARIANT, pos_hint={"center_y": 0.5})
        self.answer = Text("", theme.TITLE, theme.TEXT_PRIMARY, halign="center", pos_hint={"center_y": 0.5})
        for widget in (self.minus, self.answer, self.plus):
            self.add_widget(widget)
        self.bind(minimum_height=self.setter("height"))
        self.set_value(value)
        self._on_change = on_change

    def set_value(self, value: int) -> None:
        """Show ``value``, kept between the smallest and the largest one."""
        self.value = max(self.minimum, min(self.maximum, value))
        unit = self.unit[:-1] if self.value == 1 and self.unit.endswith("s") else self.unit
        self.answer.text = f"{self.value} {unit}".strip()
        if self._on_change is not None:
            self._on_change(self.value)
