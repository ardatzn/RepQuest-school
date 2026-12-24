"""The Home tab: the REPQUEST wordmark, the progress card and the suggested Workout A, like the original Home.

The demo profile picker opens from the person button beside the wordmark. The choice is kept by the app, so every tab
uses the same profile.
"""

from __future__ import annotations

from kivy.app import App
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.modalview import ModalView
from kivy.uix.screenmanager import Screen
from kivy.uix.widget import Widget

from repquest import theme
from repquest.demo_data import DEMO_PROFILES, WORKOUT_A, demo_exercise, profile_by_id
from repquest.features import NEW_PROFILE, Summary
from repquest.routes import WORKOUT_A_SCREEN
from repquest.team_registry import JUDITH
from repquest.ui.widgets import (
    QuestButton,
    AvatarSlot,
    Divider,
    FlowRow,
    Icon,
    IconButton,
    Panel,
    Surface,
    Text,
    TextButton,
    Wordmark,
    XpBar,
    body,
    caption,
    headline,
    label,
    padded,
    spacer,
    tab_page,
    title,
)


def xp_bar(summary: Summary) -> XpBar:
    return XpBar(summary.game_level, summary.xp_into_level, summary.xp_for_next_level)


def fitness_level_text(summary: Summary) -> str:
    return summary.fitness_level.capitalize() if summary.fitness_level else "Not tested yet"


def streak_text(days: int) -> str:
    return f"{days} training {'day' if days == 1 else 'days'} in a row"


def _fact(caption_text: str, value: Text) -> BoxLayout:
    """One captioned fact of the progress card: a small caption naming the meaning, then its value."""
    box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2))
    box.add_widget(caption(caption_text))
    box.add_widget(value)
    box.bind(minimum_height=box.setter("height"))
    return box


class HomeScreen(Screen):
    def __init__(self, **kwargs):
        kwargs.setdefault("name", "home")
        super().__init__(**kwargs)
        app = App.get_running_app()
        root, content = tab_page()
        self.add_widget(root)

        # 1. REPQUEST wordmark, with the demo profile button at the right.
        # The header is as tall as the wordmark, as in the original; the 48dp button overlaps it evenly.
        header = BoxLayout(size_hint_y=None)
        self.wordmark = Wordmark(pos_hint={"center_y": 0.5})
        header.add_widget(self.wordmark)
        header.add_widget(Widget())
        self.profile_button = IconButton("person", theme.PRIMARY_LIGHT, self.open_profile_picker,
                                         pos_hint={"center_y": 0.5})
        header.add_widget(self.profile_button)
        self.wordmark.bind(height=header.setter("height"))
        header.height = self.wordmark.height
        content.add_widget(padded(header, top=8, bottom=4))

        # 2. Progress card: avatar and game level, XP bar, then the captioned facts and the card footer.
        card = Panel()
        level_row = BoxLayout(size_hint_y=None, height=dp(72), spacing=dp(12))
        self.avatar = AvatarSlot(72, pos_hint={"center_y": 0.5})
        level_row.add_widget(self.avatar)
        self.level_text = level_text = headline("")
        level_text.color = theme.PROGRESSION
        level_text.pos_hint = {"center_y": 0.5}
        level_row.add_widget(level_text)
        level_text.bind(height=lambda *_: setattr(level_row, "height", max(dp(72), level_text.height)))
        card.add_widget(level_row)
        self.xp_box = BoxLayout(orientation="vertical", size_hint_y=None)
        self.xp_box.bind(minimum_height=self.xp_box.setter("height"))
        card.add_widget(self.xp_box)
        card.add_widget(Divider())
        self.fitness_text, self.streak_label = label(""), label("")
        card.add_widget(_fact("FITNESS LEVEL", self.fitness_text))
        card.add_widget(_fact("STREAK", self.streak_label))

        # Footer: the active demo profile and the Avatar Studio link, side by side while they fit.
        profile = BoxLayout(size_hint=(None, None), height=dp(48), spacing=dp(6))
        profile.add_widget(Icon("person", 20, theme.WARNING, pos_hint={"center_y": 0.5}))
        self.profile_label = label("", wrap=False, pos_hint={"center_y": 0.5})
        profile.add_widget(self.profile_label)
        self.profile_label.bind(width=lambda *_: setattr(profile, "width", dp(26) + self.profile_label.width))
        self.avatar_studio_button = TextButton("Avatar Studio", lambda: app.select_tab("hero"))
        card.add_widget(FlowRow([profile, self.avatar_studio_button]))
        content.add_widget(card)

        # 3. The suggested workout: Workout A, to log or to open as a read-only preview.
        workout = Panel(border=theme.PRIMARY_LIGHT)
        workout.add_widget(caption("SUGGESTED WORKOUT", theme.PRIMARY_LIGHT))
        workout.add_widget(title(WORKOUT_A.name))
        names = [demo_exercise(item.exercise_id).name for item in WORKOUT_A.exercises]
        workout.add_widget(label(" · ".join(names)))
        set_total = sum(item.set_count for item in WORKOUT_A.exercises)
        workout.add_widget(caption(f"{len(WORKOUT_A.exercises)} exercises · {set_total} sets"))
        workout.add_widget(spacer(8))
        self.log_button = QuestButton("Log a workout", primary=True,
                                      on_release=lambda: app.open_screen(JUDITH.screen_name))
        workout.add_widget(self.log_button)
        self.preview_button = QuestButton(f"Preview {WORKOUT_A.name}",
                                          on_release=lambda: app.open_screen(WORKOUT_A_SCREEN))
        workout.add_widget(self.preview_button)
        content.add_widget(workout)

        # 4. Credit, and the database status when there is a problem.
        self.status = caption("")
        content.add_widget(self.status)

        app.bind(active_user_id=self._show_profile, db_status=self._show_status)
        self._show_profile(app, app.active_user_id)
        self._show_status(app, app.db_status)
        self._show_summary(NEW_PROFILE)

    def on_pre_enter(self, *_args) -> None:
        self.refresh()

    def refresh(self) -> None:
        """Show the saved progress of the active profile."""
        self._show_summary(App.get_running_app().summary())

    def _show_summary(self, summary: Summary) -> None:
        self.avatar.set_look(summary.look.colors, summary.look.rows)
        self.level_text.text = f"Game level {summary.game_level}"
        self.xp_box.clear_widgets()
        self.xp_box.add_widget(xp_bar(summary))
        self.fitness_text.text = fitness_level_text(summary)
        self.streak_label.text = streak_text(summary.streak)

    def _show_profile(self, _app, user_id: str) -> None:
        profile = profile_by_id(user_id)
        self.profile_label.text = profile.display_name if profile else "No profile"
        if self.manager is not None:
            self.refresh()

    def _show_status(self, _app, status: str) -> None:
        problem = "" if status.startswith("Local database ready") else f" {status}"
        self.status.text = f"RepQuest School by Team Fusion, built on RepQuest by Arda Tözün. Works offline.{problem}"

    def open_profile_picker(self) -> "ProfilePicker":
        picker = ProfilePicker()
        picker.open()
        return picker


class ProfileOption(Surface, ButtonBehavior, BoxLayout):
    """One demo profile in the picker. The chosen one has a 2dp blue border and says SELECTED."""

    def __init__(self, user_id: str, name: str, note: str, selected: bool, **kwargs):
        super().__init__(orientation="vertical", size_hint_y=None, padding=dp(12), spacing=dp(2), **kwargs)
        self.user_id = user_id
        self.init_surface(theme.SURFACE, theme.PRIMARY_LIGHT if selected else theme.DIVIDER, 2 if selected else 1)
        self.add_widget(body(name, theme.TEXT_PRIMARY))
        self.add_widget(label(note, theme.TEXT_SECONDARY))
        if selected:
            self.add_widget(label("SELECTED", theme.PRIMARY_LIGHT))
        self.bind(minimum_height=lambda *_: setattr(self, "height", max(dp(48), self.minimum_height)))


class ProfilePicker(ModalView):
    """Chooses the demo profile that every tab uses."""

    def __init__(self, **kwargs):
        super().__init__(size_hint=(0.9, None), background="", background_color=(0, 0, 0, 0),
                         overlay_color=(0, 0, 0, 0.6), **kwargs)
        app = App.get_running_app()
        panel = Panel(padding=dp(16), spacing=dp(12))
        panel.add_widget(title("Demo profile"))
        panel.add_widget(label("Fictional profiles for trying the app. Every tab uses the one you choose."))
        self.options: list[ProfileOption] = []
        for profile in DEMO_PROFILES:
            option = ProfileOption(profile.user_id, profile.display_name, profile.note,
                                   profile.user_id == app.active_user_id)
            option.bind(on_release=self._choose)
            self.options.append(option)
            panel.add_widget(option)
        panel.add_widget(QuestButton("Close", on_release=self.dismiss))
        self.add_widget(panel)
        panel.bind(height=self.setter("height"))

    def _choose(self, option: ProfileOption) -> None:
        App.get_running_app().active_user_id = option.user_id
        self.dismiss()
