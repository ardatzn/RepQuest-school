"""What a finished workout has given: XP, the way to the next level, records and awards."""

from __future__ import annotations

from random import Random

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.modalview import ModalView
from kivy.uix.widget import Widget

from repquest import stats, theme
from repquest.features import Result
from repquest.ui.avatar import CharacterView
from repquest.ui.widgets import (
    ListRow, Panel, LevelBar, QuestButton, StatTile, Text, column, label, scroll_column, section,
    tile_grid,
)

_CONFETTI = ("#C8F135", "#8F7BFF", "#FFB020", "#F5F6F8", "#4ADE80")


class Confetti(Widget):
    """Pieces that fall once over the screen."""

    def __init__(self, count: int = 70, **kwargs):
        super().__init__(**kwargs)
        self._random = Random(7)
        self._count, self._pieces, self._time = count, [], 0.0
        self._event = Clock.schedule_interval(self._fall, 1 / 45)

    def _fall(self, dt: float) -> None:
        if not self.width > dp(50):
            return
        if not self._pieces:
            with self.canvas:
                for number in range(self._count):
                    Color(*theme.rgba(_CONFETTI[number % len(_CONFETTI)]))
                    size = (dp(self._random.uniform(5, 9)), dp(self._random.uniform(8, 13)))
                    self._pieces.append((Rectangle(size=size), self._random.random(), self._random.uniform(0.0, 0.9),
                                         self._random.uniform(0.32, 0.6), self._random.uniform(-0.05, 0.05)))
        self._time += min(dt, 0.05)
        for piece, left, wait, speed, drift in self._pieces:
            way = max(0.0, self._time - wait) * speed
            piece.pos = (self.x + self.width * (left + drift * way), self.top + dp(14) - (self.height + dp(30)) * way)
        if self._time > 4.2:
            self.stop()

    def stop(self) -> None:
        self._event.cancel()
        self.canvas.clear()


class ResultView(ModalView):
    """Covers the whole screen until Done is tapped."""

    def __init__(self, result: Result, **kwargs):
        super().__init__(size_hint=(1, 1), background="", background_color=theme.CLEAR, overlay_color=theme.BACKGROUND,
                         auto_dismiss=True, **kwargs)
        self.result = result
        before, after = result.before, result.after
        workout = next(item for item in after.history if item["workout_id"] == result.workout_id)
        new_stage = after.stage != before.stage
        scroll, content = scroll_column((dp(20), dp(20), dp(20), dp(12)))
        self.character = CharacterView(size_hint_y=None, height=dp(210))
        self.character.show(after)
        heading = "Level up!" if result.level_up else "Workout complete!"
        texts = [Text(heading, theme.HERO_NUMBER, theme.PRIMARY if result.level_up else theme.TEXT_PRIMARY,
                      halign="center")]
        if result.level_up:
            texts.append(Text(f"Level {after.level}" + (f" · You are now a {after.stage.name}" if new_stage else ""),
                              theme.TITLE, theme.TEXT_PRIMARY, halign="center"))
        self.bar = LevelBar(0, height=14)
        level_card = Panel(
            Text(f"+{result.xp} XP", theme.NUMBER, theme.PROGRESSION, halign="center"), self.bar,
            label(f"{after.xp_into_level:,} / {after.xp_for_next_level:,} XP to level {after.level + 1}",
                  theme.TEXT_SECONDARY, halign="center"))
        self._from = 0.0 if result.level_up else before.xp_into_level / before.xp_for_next_level
        self.bar.fraction = self._from
        self._to = after.xp_into_level / after.xp_for_next_level
        volume = stats.volume(workout["sets"])
        content.add_widget(self.character)
        content.add_widget(column(*texts, spacing=2))
        content.add_widget(level_card)
        content.add_widget(tile_grid([
            StatTile(str(len(workout["sets"])), "SETS"),
            StatTile(*(stats.volume_tile(volume) if volume else
                       (str(sum(item["reps"] for item in workout["sets"])), "REPS"))),
            StatTile(str(after.streak), "DAY STREAK", "fire", theme.WARNING),
        ], cols=3))
        if result.records:
            content.add_widget(section("New records"))
            for item in result.records:
                content.add_widget(ListRow(stats.exercise_name(item["exercise_id"]), detail=stats.set_text(item),
                                           icon="trophy", icon_color=theme.WARNING, chevron=False))
        if result.achievements:
            content.add_widget(section("Awards earned"))
            for item in result.achievements:
                content.add_widget(ListRow(item.name, detail=item.goal, icon=item.icon, chevron=False))
        self.done_button = QuestButton("Done", primary=True, on_release=self.dismiss)
        page = BoxLayout(orientation="vertical")
        page.add_widget(scroll)
        bottom = column(self.done_button, padding=(dp(20), dp(8), dp(20), dp(20)))
        page.add_widget(bottom)
        self.page = page
        self.add_widget(page)
        self.confetti = Confetti() if result.level_up or result.records or result.achievements else None

    def on_open(self) -> None:
        Animation(fraction=self._to, duration=0.9, t="out_cubic").start(self.bar)
        window = self.get_root_window()
        if self.confetti and window:  # A fast tap on Done can close the view before it is fully open.
            self.confetti.size, self.confetti.pos = self.size, self.pos
            window.add_widget(self.confetti)

    def on_dismiss(self) -> None:
        if self.confetti:
            self.confetti.stop()
            if self.confetti.parent:
                self.confetti.parent.remove_widget(self.confetti)
