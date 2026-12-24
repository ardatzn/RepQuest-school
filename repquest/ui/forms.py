"""Input widgets in the RepQuest style: choice buttons, text fields, a drop-down list and the profile switch."""

from __future__ import annotations

from collections.abc import Callable, Hashable, Sequence

from kivy.app import App
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.spinner import Spinner, SpinnerOption
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from repquest import theme
from repquest.assignments import Assignment
from repquest.demo_data import DEMO_PROFILES
from repquest.ui.widgets import Panel, QuestButton, Text, body, bullet_list, caption, ensure_font, label


def column(*widgets: Widget, spacing: float = 4) -> BoxLayout:
    """A column that grows to fit its widgets."""
    box = BoxLayout(orientation="vertical", size_hint_y=None, height=0, spacing=dp(spacing))
    box.bind(minimum_height=box.setter("height"))
    for widget in widgets:
        box.add_widget(widget)
    return box


def rebuild(container: Widget, widgets: Sequence[Widget]) -> None:
    """Replace the children of ``container`` with ``widgets``, in order."""
    container.clear_widgets()
    for widget in widgets:
        container.add_widget(widget)


def message_label() -> Text:
    """A status line that takes no space while it is empty."""
    line = label("")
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


def assignment_panel(item: Assignment) -> Panel:
    """The assignment of a student, shown under the finished feature."""
    panel = Panel()
    for widget in (
        caption("ASSIGNMENT"), body(item.summary, theme.TEXT_PRIMARY), bullet_list(item.will_build),
        caption("ACCEPTANCE EXAMPLE"), body(item.acceptance_example),
        caption("FOLDER"), label(f"{item.folder}/"),
    ):
        panel.add_widget(widget)
    return panel


class ChoiceRow(GridLayout):
    """Buttons of which exactly one is chosen. The chosen one has the blue primary fill."""

    def __init__(self, options: Sequence[tuple[Hashable, str]], selected: Hashable = None,
                 on_change: Callable[[Hashable], None] | None = None, cols: int | None = None, **kwargs):
        super().__init__(cols=cols or len(options), size_hint_y=None, spacing=dp(8), **kwargs)
        self._on_change = on_change
        self.buttons: dict[Hashable, QuestButton] = {}
        for value, text in options:
            button = QuestButton(text, on_release=lambda value=value: self.choose(value))
            button.padding = (dp(4), dp(12))  # Narrow columns keep words like "Shoulders" on one line.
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


class ProfileSwitch(ChoiceRow):
    """Chooses the active demo profile, like the person button on Home. Every screen follows the choice."""

    def __init__(self, **kwargs):
        app = App.get_running_app()
        super().__init__([(profile.user_id, profile.display_name) for profile in DEMO_PROFILES],
                         selected=app.active_user_id,
                         on_change=lambda user_id: setattr(app, "active_user_id", user_id), **kwargs)
        app.bind(active_user_id=lambda _app, user_id: self.show(user_id))


class FormField(TextInput):
    """A one-line text field in the dark theme."""

    def __init__(self, hint: str, **kwargs):
        ensure_font()
        size = theme.font_px(theme.BODY.size)
        super().__init__(
            hint_text=hint, multiline=False, write_tab=False, size_hint_y=None, height=max(dp(48), size * 1.5 + dp(24)),
            font_name=theme.FONT_NAME, font_size=size, padding=(dp(12), dp(12)),
            background_normal="", background_active="", background_color=theme.SURFACE_VARIANT,
            foreground_color=theme.TEXT_PRIMARY, hint_text_color=theme.TEXT_SECONDARY,
            cursor_color=theme.PRIMARY_LIGHT, selection_color=(*theme.PRIMARY_LIGHT[:3], 0.4), **kwargs,
        )


class _DropOption(SpinnerOption):
    def __init__(self, **kwargs):
        super().__init__(font_name=theme.FONT_NAME, font_size=theme.font_px(theme.LABEL.size), background_normal="",
                         background_down="", background_color=theme.SURFACE_VARIANT, color=theme.TEXT_PRIMARY,
                         shorten=True, shorten_from="right", halign="left", valign="middle", padding=(dp(12), 0),
                         **kwargs)
        self.height = max(dp(48), self.font_size * 2)
        self.bind(size=self.setter("text_size"))


class DropList(Spinner):
    """A drop-down list in the dark theme."""

    def __init__(self, values: Sequence[str], **kwargs):
        ensure_font()
        super().__init__(
            text=values[0], values=values, option_cls=_DropOption, size_hint_y=None, font_name=theme.FONT_NAME,
            font_size=theme.font_px(theme.BODY.size), background_normal="", background_down="",
            background_color=theme.SURFACE_VARIANT, color=theme.PRIMARY_LIGHT, shorten=True, shorten_from="right",
            halign="left", valign="middle", padding=(dp(12), 0), **kwargs,
        )
        self.height = max(dp(48), self.font_size * 2)
        self.bind(size=self.setter("text_size"))
        self._dropdown.max_height = dp(320)
