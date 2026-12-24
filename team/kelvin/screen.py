"""Kelvin Chukwukelu's screen: Friends and Weekly Leaderboard.

Opened from Progress → Friends & Weekly Leaderboard.
From top to bottom: the active profile, the friend requests, the leaderboard of the chosen week and the assignment.
"""

from __future__ import annotations

from kivy.app import App
from kivy.logger import Logger
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.utils import escape_markup

from repquest import theme
from repquest.demo_data import DEMO_PROFILES
from repquest.ui.forms import ProfileSwitch, assignment_panel, column, rebuild
from repquest.ui.student import StudentScreen
from repquest.ui.widgets import Panel, QuestButton, body, caption, label
from team.kelvin import social
from team.kelvin.assignment import ASSIGNMENT

LOAD_ERROR = "Error: The friends could not be read. Close the app and try again."
SAVE_ERROR = "Error: The friend request could not be saved. Please try again."
NO_FRIENDS = "Add a friend to compare your week."


class FriendsLeaderboardScreen(StudentScreen):
    assignment = ASSIGNMENT

    def build_body(self, body_box) -> None:
        self.week_start = social.week_of(App.get_running_app().today())
        self.friend_buttons: dict[str, QuestButton] = {}

        self.friend_box = column(spacing=8)
        friends = Panel()
        friends.add_widget(caption("FRIENDS"))
        friends.add_widget(self.friend_box)

        self.week_text = body("", theme.TEXT_PRIMARY)
        self.previous_button = QuestButton("Previous", on_release=lambda: self.move_week(-1))
        self.next_button = QuestButton("Next", on_release=lambda: self.move_week(1))
        week_buttons = BoxLayout(size_hint_y=None, spacing=dp(8))
        week_buttons.bind(minimum_height=week_buttons.setter("height"))
        week_buttons.add_widget(self.previous_button)
        week_buttons.add_widget(self.next_button)
        self.board_box = column(spacing=8)
        board = Panel()
        for widget in (caption("WEEKLY LEADERBOARD"), self.week_text, self.board_box, week_buttons):
            board.add_widget(widget)

        for widget in (column(caption("PROFILE"), ProfileSwitch()), friends, board, assignment_panel(self.assignment)):
            body_box.add_widget(widget)

    def on_pre_enter(self, *args) -> None:
        self.week_start = social.week_of(App.get_running_app().today())  # Always open with the current week.
        super().on_pre_enter(*args)

    # Actions ---------------------------------------------------------------------------------------------------------

    def move_week(self, weeks: int) -> None:
        self.week_start = social.move_week(self.week_start, weeks)
        self.refresh()

    def send_or_accept(self, other_id: str, status: str) -> None:
        app = App.get_running_app()
        try:
            with app.open_data():
                if status == social.NONE:
                    social.send_friend_request(app.active_user_id, other_id)
                else:
                    social.accept_friend_request(app.active_user_id, other_id)
        except Exception:
            Logger.exception("FriendsLeaderboard: the friend request could not be saved")
            rebuild(self.friend_box, [label(SAVE_ERROR, theme.WARNING)])
            return
        self.refresh()

    # Content ---------------------------------------------------------------------------------------------------------

    def refresh(self) -> None:
        app = App.get_running_app()
        user_id = app.active_user_id
        others = [profile for profile in DEMO_PROFILES if profile.user_id != user_id]
        try:
            with app.open_data():
                states = {profile.user_id: social.friendship_status(user_id, profile.user_id) for profile in others}
                board = social.weekly_leaderboard(user_id, self.week_start)
        except Exception:  # The app must stay open; the log has the details.
            Logger.exception("FriendsLeaderboard: the friends could not be read")
            rebuild(self.friend_box, [label(LOAD_ERROR, theme.WARNING)])
            rebuild(self.board_box, [])
            return

        self.friend_buttons = {}
        friend_lines = []
        for profile in others:
            friend_lines += self._friend_lines(profile, states[profile.user_id])
        rebuild(self.friend_box, friend_lines)

        this_week = social.week_of(app.today())
        self.week_text.text = f"Week of Monday {self.week_start}" + (" (this week)" if self.week_start == this_week else "")
        rows = [self._board_row(row, row["user_id"] == user_id) for row in board]
        if len(board) == 1:
            rows.append(label(NO_FRIENDS))
        rebuild(self.board_box, rows)

    def _friend_lines(self, profile, status: str) -> list:
        name = profile.display_name
        text = {
            social.NONE: f"You and {name} are not friends yet.",
            social.SENT: f"Request sent. Choose {name} above to accept it.",
            social.RECEIVED: f"{name} sent you a friend request.",
            social.FRIENDS: f"You and {name} are friends.",
        }[status]
        lines = [label(text, theme.SUCCESS if status == social.FRIENDS else theme.TEXT_PRIMARY)]
        if status in (social.NONE, social.RECEIVED):
            action = "Send friend request" if status == social.NONE else "Accept friend request"
            button = QuestButton(action, primary=True,
                                 on_release=lambda: self.send_or_accept(profile.user_id, status))
            self.friend_buttons[profile.user_id] = button
            lines.append(button)
        return lines

    @staticmethod
    def _board_row(row: dict, is_me: bool) -> BoxLayout:
        name = f"{row['rank']}. {escape_markup(row['display_name'])}" + (" · You" if is_me else "")
        line = BoxLayout(size_hint_y=None, spacing=dp(8))
        line.bind(minimum_height=line.setter("height"))
        line.add_widget(label(name, theme.PRIMARY_LIGHT if is_me else theme.TEXT_PRIMARY, pos_hint={"top": 1}))
        line.add_widget(label(f"{row['week_xp']} XP", theme.PROGRESSION, wrap=False, pos_hint={"top": 1}))
        return line
