"""Duru Göktaş's screen: XP, Game Levels, and Avatar.

Opened from Hero → Avatar Studio.
From top to bottom: the avatar, the game level with total XP, the avatar stages, the XP history and the assignment.
"""

from __future__ import annotations

from kivy.app import App
from kivy.logger import Logger
from kivy.metrics import dp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout

from repquest import theme
from repquest.demo_data import profile_by_id
from repquest.ui.forms import assignment_panel, column, rebuild
from repquest.ui.student import StudentScreen
from repquest.ui.widgets import AvatarSlot, Panel, XpBar, caption, label, title
from team.duru import gamification
from team.duru.assignment import ASSIGNMENT

NO_XP = "No XP yet. Finish a workout in Training → History."
LOAD_ERROR = "Error: The XP could not be read. Close the app and try again."
SHOWN_AWARDS = 10


class ProgressAvatarScreen(StudentScreen):
    assignment = ASSIGNMENT

    def build_body(self, body_box) -> None:
        avatar_box = AnchorLayout(size_hint_y=None, height=dp(160))
        self.avatar = AvatarSlot(160)
        avatar_box.add_widget(self.avatar)
        self.stage_text = title("", halign="center")
        self.profile_text = label("", halign="center")

        self.level_box = column(spacing=8)
        self.stage_box = column(spacing=8)
        self.award_box = column()
        panels = [Panel(), Panel(), Panel()]
        for panel, heading, box in zip(panels, ("GAME LEVEL", "AVATAR STAGES", "XP HISTORY"),
                                       (self.level_box, self.stage_box, self.award_box)):
            panel.add_widget(caption(heading))
            panel.add_widget(box)
        for widget in (avatar_box, column(self.stage_text, self.profile_text), *panels, assignment_panel(self.assignment)):
            body_box.add_widget(widget)

    def refresh(self) -> None:
        app = App.get_running_app()
        profile = profile_by_id(app.active_user_id)
        self.profile_text.text = profile.display_name if profile else app.active_user_id
        try:
            with app.open_data():
                total = gamification.total_xp(app.active_user_id)
                awards = gamification.xp_history(app.active_user_id)
        except Exception:  # The app must stay open; the log has the details.
            Logger.exception("ProgressAvatar: the XP could not be read")
            rebuild(self.level_box, [label(LOAD_ERROR, theme.WARNING)])
            return
        level = gamification.game_level(total)
        look = gamification.avatar_look(level)
        self.avatar.set_look(look.colors, look.rows)
        self.stage_text.text = look.name
        rebuild(self.level_box, [
            title(f"Game level {level}", theme.PROGRESSION),
            label(f"{total} XP in total"),
            XpBar(level, gamification.xp_into_level(total), gamification.XP_PER_LEVEL),
            caption(f"Every completed set gives {gamification.XP_PER_SET} XP. XP never changes the fitness level."),
        ])
        rebuild(self.stage_box, [self._stage_row(stage, level) for stage in gamification.AVATAR_STAGES])
        lines = [label(f"{award['earned_date']}: +{award['xp']} XP") for award in awards[:SHOWN_AWARDS]]
        if len(awards) > SHOWN_AWARDS:
            lines.append(caption(f"The newest {SHOWN_AWARDS} of {len(awards)} awards."))
        rebuild(self.award_box, lines or [label(NO_XP, theme.TEXT_PRIMARY)])

    @staticmethod
    def _stage_row(stage: gamification.AvatarStage, level: int) -> BoxLayout:
        reached = level >= stage.first_level
        row = BoxLayout(size_hint_y=None, spacing=dp(12))
        avatar = AvatarSlot(56, pos_hint={"center_y": 0.5}, opacity=1 if reached else 0.35)
        avatar.set_look(stage.colors, stage.rows)
        texts = column(label(stage.name, theme.TEXT_PRIMARY if reached else theme.TEXT_SECONDARY),
                       label("Reached" if reached else f"From game level {stage.first_level}",
                             theme.SUCCESS if reached else theme.TEXT_SECONDARY), spacing=2)
        texts.pos_hint = {"center_y": 0.5}
        row.add_widget(avatar)
        row.add_widget(texts)
        texts.bind(height=lambda _box, height: setattr(row, "height", max(dp(56), height)))
        row.height = dp(56)
        return row
