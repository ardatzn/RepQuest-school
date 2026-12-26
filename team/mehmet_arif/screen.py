"""Mehmet Arif Yörük's screen: Database and Integration.

Opened from Settings with five taps on Version, because it is a screen for the team and not for training.
From top to bottom: the demo flow, the database status, the readiness of every team feature and the assignment.
Nothing touches the database until the screen is opened, so it does not slow down the start of the app.
"""

# WHAT THIS FILE DOES: it draws my screen, "Database and Integration".
# It has no database rules itself. It asks integration.py for the data and shows the answer.
# How to open it: Settings -> tap Version five times.
#
# This line lets us write modern type hints on older Python versions.
from __future__ import annotations

# date = the day of today. groupby = put items with the same owner together.
from datetime import date
from itertools import groupby

# Kivy is the library that draws the app. App = the running app, Clock = run something a little later,
# Logger = write errors to the log, dp = a size that looks the same on every phone, BoxLayout = a row or a column.
from kivy.app import App
from kivy.clock import Clock
from kivy.logger import Logger
from kivy.metrics import dp
# A box that puts its content in a row or in a column.
from kivy.uix.boxlayout import BoxLayout
# escape_markup = show a name exactly as it is. get_hex_from_color = change a color into text such as "3fb950".
from kivy.utils import escape_markup, get_hex_from_color

# Shared parts of the team: the colors, the demo data and the ready-made buttons, panels and texts.
from repquest import theme
# The two demo people and Workout A.
from repquest.demo_data import DEMO_PROFILES, WORKOUT_A
# The base screen that all team members use.
from repquest.ui.student import StudentScreen
# Ready-made parts: Panel = a box with a frame, QuestButton = the big button, the others are texts in different styles.
from repquest.ui.widgets import Panel, QuestButton, body, bullet_list, caption, label
# My own part: the flow, and the text of my assignment.
from team.mehmet_arif import integration
# The text of my assignment. It is in assignment.py.
from team.mehmet_arif.assignment import ASSIGNMENT

# All texts of the screen are here in one place, so they are easy to find and change.
RUN_TEXT = "Run demo flow"
# The text of the button while the demo is running.
RUNNING_TEXT = "Running..."
# The text under the button before the first run.
DEMO_INFO = "Runs the full flow for Deniz and Ece in a separate temporary database."
# The three error messages. They use simple words, because the user sees them.
DATABASE_ERROR = "The database could not be opened. Close the app and try again."
FEATURES_ERROR = "The feature status could not be read."
DEMO_ERROR = "The demo could not finish. Please try again."

# Green for "ready", yellow for "temporary" and gray for "not ready".
# The status is always written as a word as well. Color only supports it.
STATE_COLORS = {
    integration.READY: theme.SUCCESS,
    integration.TEMPORARY: theme.WARNING,
    integration.NOT_READY: theme.TEXT_SECONDARY,
}

# Two short waiting times. They are explained in run_demo() and _unlock() below.
START_DELAY = 0.1  # Seconds, so that "Running..." is drawn before the demo starts.
UNLOCK_DELAY = 0.3  # Seconds, so that taps made while the demo was running are ignored.


# Small helper: make an empty column. Its height grows with its content.
def _column(spacing: float = 4) -> BoxLayout:
    """A column that grows to fit its lines."""
    # size_hint_y=None means: we choose the height ourselves.
    box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(spacing))
    # When the content grows, the box grows too.
    box.bind(minimum_height=box.setter("height"))
    return box


# Small helper: empty a box and put new lines into it.
def _show(box: BoxLayout, *lines) -> None:
    """Replace the content of ``box``."""
    # Remove the old lines, then add the new ones from top to bottom.
    box.clear_widgets()
    for line in lines:
        box.add_widget(line)


# Small helper: an error line. It always starts with the word "Error".
def _error(text: str):
    # label() makes a small text. theme.WARNING is the yellow color.
    return label(f"Error: {text}", theme.WARNING)


# Small helper: change a function name into normal text for the user.
def _readable(function_name: str) -> str:
    """``award_workout_xp`` as ``Award workout XP``."""
    # Example: "game_level" -> "game level" -> "Game level". At the end, "xp" becomes "XP".
    return function_name.replace("_", " ").capitalize().replace("xp", "XP")


# The screen itself. It is based on StudentScreen, the shared base screen of all team members.
class DatabaseIntegrationScreen(StudentScreen):
    # The base screen reads the title and the student name from here.
    assignment = ASSIGNMENT

    # Build the screen. Kivy needs this only once.
    def build_body(self, body_box) -> None:
        # False = no demo is running now.
        self._running = False
        # The button. When you tap it, run_demo() starts.
        self.run_button = QuestButton(RUN_TEXT, primary=True, on_release=self.run_demo)
        # Three empty boxes. We fill them later with the demo result, the table numbers and the feature list.
        self.demo_box, self.database_box, self.features_box = _column(), _column(), _column()

        # Panel 1: the title, the button and the demo result.
        demo = Panel()
        # add_widget() puts something on the screen. The order here is the order on the screen.
        demo.add_widget(caption("DEMO FLOW"))
        demo.add_widget(self.run_button)
        demo.add_widget(self.demo_box)
        # Under the button, so the button is visible without scrolling. The result replaces this text.
        _show(self.demo_box, label(DEMO_INFO))

        # Panel 2: the state of the database.
        database = Panel()
        # First the title, then the box for the numbers.
        database.add_widget(caption("DATABASE"))
        database.add_widget(self.database_box)

        # Panel 3: the features of the team.
        features = Panel()
        # First the title, then the box for the feature list.
        features.add_widget(caption("TEAM FEATURES"))
        features.add_widget(self.features_box)

        # Put the four panels on the screen, from top to bottom.
        for panel in (demo, database, features, self._assignment_panel()):
            # Add each panel under the last one.
            body_box.add_widget(panel)

    # Panel 4: the text of my assignment.
    def _assignment_panel(self) -> Panel:
        # Take the assignment and make an empty panel.
        item = self.assignment
        panel = Panel()
        # All texts of the assignment, in the order in which we show them.
        for widget in (
            caption("ASSIGNMENT"), body(item.summary, theme.TEXT_PRIMARY), bullet_list(item.will_build),
            caption("ACCEPTANCE EXAMPLE"), body(item.acceptance_example),
            caption("FOLDER"), label(f"{item.folder}/"),
        ):
            # Add each text to the panel.
            panel.add_widget(widget)
        return panel

    # Kivy calls this every time the screen is going to open. So the numbers are always new.
    def on_pre_enter(self, *args) -> None:
        # First do the normal work of the base screen. Then read the database and the features again.
        super().on_pre_enter(*args)
        self._refresh_database()
        self._refresh_features()

    # Database and features -------------------------------------------------------------------------------------------

    # Read the database and show the number of rows of each table.
    def _refresh_database(self) -> None:
        try:
            # Use the real database of the app, create missing tables and count the rows.
            with integration.use_database(App.get_running_app().database_path()):
                # Make the tables ready and count their rows.
                integration.prepare_database()
                counts = integration.table_counts()
        # If something goes wrong, show a short message. The app must not close.
        except Exception:  # The app must stay open; the log has the details.
            # Write the technical details to the log, for the developer.
            Logger.exception("DatabaseIntegration: database setup failed")
            # Show a simple message to the user, and stop here.
            _show(self.database_box, _error(DATABASE_ERROR))
            return
        # Everything worked: show "Ready" and one line for each table.
        _show(self.database_box, label(f"Ready · {len(counts)} tables", theme.SUCCESS),
              *(label(f"{table}: {count}") for table, count in counts.items()))

    # Show the 13 features with their owner and state.
    def _refresh_features(self) -> None:
        # "try" = try this. If there is an error, go to "except" and do not close the app.
        try:
            # Ask integration.py for the state of all features.
            features = integration.feature_status()
        except Exception:
            # The same as above: details to the log, a simple message to the user.
            Logger.exception("DatabaseIntegration: feature status failed")
            _show(self.features_box, _error(FEATURES_ERROR))
            return
        # The first line is a summary, for example "13 ready", with the number of each state.
        states = [item["state"] for item in features]
        # states.count() counts how many times a word is in the list.
        lines = [label(" · ".join(f"{states.count(state)} {state}" for state in STATE_COLORS), theme.TEXT_PRIMARY)]
        # Then one group for each owner, with the owner's name on top.
        for owner, items in groupby(features, key=lambda item: item["owner"]):
            # A small column for this owner: the name, then one line for each feature.
            group = _column(2)
            _show(group, label(owner, theme.TEXT_PRIMARY), *(self._feature_line(item) for item in items))
            lines.append(group)
        # Show everything in panel 3.
        _show(self.features_box, *lines)

    # One line, for example "Game level: ready". Only the last word has a color.
    @staticmethod
    def _feature_line(item: dict):
        # Choose the color for the state.
        color = get_hex_from_color(STATE_COLORS[item["state"]])
        # [color=...] is Kivy's way to color only a part of a text.
        return label(f"{_readable(item['name'])}: [color={color}]{item['state']}[/color]")

    # Demo flow -------------------------------------------------------------------------------------------------------

    # This runs when you tap the button.
    def run_demo(self) -> None:
        """Start the demo once. More taps are ignored until it is finished."""
        # A demo is already running, so ignore this tap.
        if self._running:
            return
        # Lock the button, change its text to "Running..." and clear the old result.
        self._running = True
        # Change the button text and remove the old result.
        self.run_button.label.text = RUNNING_TEXT
        self.demo_box.clear_widgets()
        # Not a thread: the flow selects its database for the whole app, so nothing else may run at the same time.
        # Start the demo after 0.1 seconds. Without this pause, the text "Running..." would not be visible.
        Clock.schedule_once(self._finish_demo, START_DELAY)

    # This does the real work, 0.1 seconds after the tap.
    def _finish_demo(self, _dt) -> None:
        try:
            # Get the private folder of the app. The temporary database is made there and deleted at the end.
            folder = App.get_running_app().user_data_dir  # Private and writable, also on Android.
            # Run the demo with today's date and change the result into lines of text.
            result = integration.run_temporary_demo(folder, date.today().isoformat())
            lines = self._demo_lines(result)
        # If the demo fails, write the details to the log and show a short message.
        except Exception:
            # Write the details to the log and prepare the error message.
            Logger.exception("DatabaseIntegration: demo flow failed")
            lines = [_error(DEMO_ERROR)]
        # Show the result under the button, and unlock the button a moment later.
        _show(self.demo_box, *lines)
        # Do not unlock at once. Taps that were waiting must be ignored first.
        Clock.schedule_once(self._unlock, UNLOCK_DELAY)

    # Unlock the button again.
    def _unlock(self, _dt) -> None:
        # A new demo can start now, and the button has its normal text again.
        self._running = False
        self.run_button.label.text = RUN_TEXT

    # Change the result of the demo into lines of text.
    @staticmethod
    def _demo_lines(result: dict) -> list:
        # Start with an empty list of lines.
        lines = []
        # Two lines for each person: the name, then the workout with its sets and XP.
        for profile in DEMO_PROFILES:
            # Take the result of this person from the big result.
            outcome = result["profiles"][profile.user_id]
            # history[0] is the newest workout. It tells us how many sets were saved.
            set_count = outcome["history"][0]["set_count"]
            # Line 1: the name.
            lines.append(label(escape_markup(profile.display_name), theme.TEXT_PRIMARY))
            # Line 2: for example "Workout A, 9 sets, +90 XP".
            lines.append(label(f"{WORKOUT_A.name} · {set_count} sets · +{outcome['xp']} XP"))
        # Then the weekly leaderboard.
        # The two demo profiles are friends, so both see the same leaderboard.
        leaderboard = result["profiles"][DEMO_PROFILES[0].user_id]["leaderboard"]
        # The title and the week, then one line for each person.
        lines += [caption("WEEKLY LEADERBOARD"), label(f"Week of Monday {result['week_start']}")]
        lines += [label(f"{escape_markup(row['display_name'])}: {row['week_xp']} XP", theme.TEXT_PRIMARY)
                  for row in leaderboard]
        # Count how many temporary functions were used. In version 2.0.0 it is 0, so the yellow line is not shown.
        temporary = sum(item["state"] == integration.TEMPORARY for item in result["features"])
        # Show the yellow line only if the number is not 0.
        if temporary:
            lines.append(label(f"{temporary} temporary stand-ins were used. They are not finished features.",
                               theme.WARNING))
        # The last line tells the user that the demo left nothing behind.
        lines.append(caption("The demo database was deleted."))
        # Give all lines back.
        return lines
