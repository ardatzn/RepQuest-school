"""Kelvin Chukwukelu's screen: Friends and Weekly Leaderboard.

Opened from Progress → Leaderboard. The friends are the other people who use the app on this phone.
"""

from __future__ import annotations

from datetime import date, timedelta

from kivy.app import App
from kivy.logger import Logger
from kivy.metrics import dp
from kivy.utils import escape_markup

from repquest import routes, store, theme
from repquest.ui.student import StudentScreen
from repquest.ui.widgets import (
    Icon, IconButton, ListRow, Panel, LevelBar, QuestButton, Text, column, empty_state, label, rebuild, row, section,
)
from team.kelvin import social
from team.kelvin.assignment import ASSIGNMENT

LOAD_ERROR = "The friends could not be read. Close the app and try again."
MEDALS = {1: "#FFD54A", 2: "#C9D1DC", 3: "#D9925A"}


class FriendsLeaderboardScreen(StudentScreen):
    assignment = ASSIGNMENT
    page_title = "Leaderboard"

    def build_body(self, body_box) -> None:
        self.week_offset = 0  # 0 is this week, -1 is last week.
        self.week_text = Text("", theme.BUTTON, theme.TEXT_PRIMARY, halign="center")
        self.previous = IconButton("chevron_left", lambda: self.change_week(-1), fill=theme.SURFACE)
        self.next = IconButton("chevron_right", lambda: self.change_week(1), fill=theme.SURFACE)
        self.board_box, self.friends_box = column(spacing=10), column(spacing=10)
        for widget in (row(self.previous, self.week_text, self.next), self.board_box, section("Friends"),
                       self.friends_box):
            body_box.add_widget(widget)

    def on_pre_enter(self, *args) -> None:
        self.week_offset = 0
        super().on_pre_enter(*args)

    def refresh(self) -> None:
        try:
            with App.get_running_app().open_data():
                self._show_board()
                self._show_friends()
        except Exception:  # The app must stay open; the log has the details.
            Logger.exception("Friends: could not load")
            rebuild(self.board_box, [])
            rebuild(self.friends_box, [label(LOAD_ERROR, theme.WARNING)])

    def _show_friends(self) -> None:
        app = App.get_running_app()
        me = app.active_user_id
        others = [person for person in store.people() if person["user_id"] != me]
        add = QuestButton("Add a person", icon="person_add", on_release=lambda: app.open_screen(routes.SETTINGS))
        rebuild(self.friends_box, [self._friend_row(me, person) for person in others] + [add] if others else
                [empty_state("group", "Train together", "Add the people who also use this phone.", add)])

    def _friend_row(self, me: str, person: dict):
        name, other = escape_markup(person["display_name"]), person["user_id"]
        state = social.friendship_state(me, other)
        if state == "friends":
            return ListRow(name, detail="Friends", icon="person", trailing=Icon("check", 22, theme.SUCCESS))
        if state == "sent":
            return ListRow(name, lambda: App.get_running_app().use_person(other),
                           f"Request sent. Switch to {name} to accept it.", icon="person", trailing=Icon("swap", 22))
        if state == "received":
            return ListRow(name, lambda: self._act(social.accept_friend_request, me, other), "Tap to accept the request",
                           icon="person", trailing=Icon("person_add", 24, theme.PRIMARY))
        return ListRow(name, lambda: self._act(social.send_friend_request, me, other), "Tap to send a friend request",
                       icon="person", trailing=Icon("add", 24, theme.PRIMARY))

    def _show_board(self) -> None:
        app = App.get_running_app()
        me = app.active_user_id
        monday = date.fromisoformat(social.week_start_of(date.fromisoformat(app.today())))
        monday += timedelta(weeks=self.week_offset)
        sunday = monday + timedelta(days=6)
        names = {0: "This week", -1: "Last week"}
        dates = f"{monday.day} {monday:%b} – {sunday.day} {sunday:%b}"
        self.week_text.text = f"{names[self.week_offset]} · {dates}" if self.week_offset in names else dates
        self.next.disabled = self.week_offset == 0
        self.next.opacity = 0.35 if self.next.disabled else 1
        board = social.weekly_leaderboard(me, monday.isoformat())
        most = max(item["week_xp"] for item in board) or 1
        # The same XP gives the same rank.
        rebuild(self.board_box, [self._board_row(1 + sum(other["week_xp"] > item["week_xp"] for other in board), item,
                                                 item["user_id"] == me, most) for item in board])

    @staticmethod
    def _board_row(rank: int, item: dict, is_me: bool, most: int) -> Panel:
        medal = theme.rgba(MEDALS[rank]) if rank in MEDALS and item["week_xp"] else theme.TEXT_SECONDARY
        return Panel(row(
            Text(str(rank), theme.NUMBER, medal, halign="center", size_hint_x=None, width=dp(30)),
            column(row(Text(escape_markup(item["display_name"]) + (" (you)" if is_me else ""), theme.BUTTON,
                            theme.TEXT_PRIMARY),
                       Text(f"{item['week_xp']:,} XP", theme.BUTTON, theme.TEXT_PRIMARY, halign="right",
                            size_hint_x=0.6), spacing=8),
                   LevelBar(item["week_xp"] / most, theme.PROGRESSION, height=8), spacing=6)),
            border=theme.PRIMARY if is_me else None, padding=dp(12))

    def _act(self, action, me: str, other: str) -> None:
        try:
            with App.get_running_app().open_data():
                action(me, other)
        except Exception:  # For example a second tap. refresh() shows the real state.
            Logger.exception("Friends: action failed")
        self.refresh()

    def change_week(self, step: int) -> None:
        self.week_offset = min(0, self.week_offset + step)
        self.refresh()
