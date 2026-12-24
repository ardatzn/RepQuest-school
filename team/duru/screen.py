"""Duru Göktaş's screen: the stages of the character and the awards.

Opened from Character → Stages and awards. The Character tab itself shows the level, the XP and the muscles.
"""

from __future__ import annotations

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from repquest import theme
from repquest.ui.avatar import CharacterView
from repquest.ui.student import StudentScreen, load_error
from repquest.ui.widgets import (
    IconTile, Panel, LevelBar, Text, caption, column, label, rebuild, row, section,
)
from team.duru import gamification
from team.duru.assignment import ASSIGNMENT


class ProgressAvatarScreen(StudentScreen):
    assignment = ASSIGNMENT
    page_title = "Stages and awards"

    def build_body(self, body_box) -> None:
        self.box = body_box

    def refresh(self) -> None:
        summary = self.summary()
        if summary is None:
            rebuild(self.box, [load_error()])
            return
        awards = gamification.achievements(summary.history)
        earned = [item for item in awards if item[1] >= item[0].target]
        still_open = [item for item in awards if item[1] < item[0].target]
        self.stage_cards = [self._stage_card(stage, summary) for stage in gamification.AVATAR_STAGES]
        stages = [row(*self.stage_cards[start:start + 3], spacing=10, align="top") for start in range(0, 6, 3)]
        self.award_cards = [self._award_card(*item) for item in [*earned, *still_open]]
        rebuild(self.box, [
            section("Stages"), *stages,
            section("Awards", label(f"{len(earned)} of {len(awards)}", theme.TEXT_SECONDARY, wrap=False)),
            *self.award_cards,
        ])

    @staticmethod
    def _stage_card(stage: gamification.AvatarStage, summary) -> Panel:
        """The character in the clothes of this stage. A stage that is not reached yet is dim."""
        reached = summary.level >= stage.first_level
        picture = CharacterView(glow=False, size_hint_y=None, height=dp(96), opacity=1 if reached else 0.3)
        picture.show_look(stage, summary.growth, *(summary.settings[key] for key in ("skin", "hair_color", "hair_style")))
        return Panel(picture,
                     Text(stage.name, theme.LABEL, theme.TEXT_PRIMARY if reached else theme.TEXT_SECONDARY,
                          halign="center"),
                     caption(f"LEVEL {stage.first_level}", halign="center"),
                     border=theme.PRIMARY if stage == summary.stage else None, padding=(dp(4), dp(8)), spacing=dp(2))

    @staticmethod
    def _award_card(item: gamification.Achievement, value: float) -> Panel:
        done = value >= item.target
        shown = f"{min(value, item.target):,.0f} / {item.target:,}"
        texts = column(Text(item.name, theme.BUTTON, theme.TEXT_PRIMARY), label(item.goal, theme.TEXT_SECONDARY),
                       spacing=1)
        if not done and item.target > 1:
            texts.add_widget(BoxLayout(size_hint_y=None, height=dp(4)))
            texts.add_widget(LevelBar(value / item.target, theme.PRIMARY, height=6))
            texts.add_widget(caption(shown))
        return Panel(row(IconTile(item.icon if done else "lock", theme.ON_PRIMARY if done else theme.TEXT_SECONDARY,
                                  theme.PRIMARY if done else theme.SURFACE_VARIANT), texts),
                     padding=dp(12))
