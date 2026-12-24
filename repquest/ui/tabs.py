"""The Training tab with the plan, and the Character tab."""

from __future__ import annotations

from kivy.app import App
from kivy.metrics import dp

from repquest import character, routes, store, theme
from repquest.contracts import MUSCLE_GROUPS
from repquest.features import Summary
from repquest.navigation import HERO, TRAINING
from repquest.ui.avatar import CharacterView
from repquest.ui.cards import level_texts, plan_day_card
from repquest.ui.forms import ChipGroup
from repquest.ui.student import AppScreen, load_error
from repquest.ui.widgets import (
    Badge, Dialog, IconButton, ListRow, Panel, LevelBar, QuestButton, StatTile, Text, caption, column, empty_state,
    label, rebuild, row, section, tab_page, tile_grid,
)
from team.arda.plan_generator import MAX_TRAINING_DAYS
from team.duru import gamification


class TrainingScreen(AppScreen):
    def __init__(self, **kwargs):
        super().__init__(name=TRAINING.root, **kwargs)
        root, self.content = tab_page()
        self.add_widget(root)

    def refresh(self) -> None:
        app = App.get_running_app()
        summary = self.summary()
        if summary is None:
            rebuild(self.content, [load_error()])
            return
        log = app.manager.get_screen(routes.LOG)
        days, next_day = summary.plan_days(), summary.next_plan_day()
        self.start_button = QuestButton("Start empty workout", icon="add", on_release=lambda: log.begin(app.today()))
        if summary.draft:
            self.start_button = QuestButton("Continue workout", primary=True, icon="play", on_release=log.resume)
        self.library_row = ListRow("Exercise library", lambda: app.open_screen(routes.LIBRARY), "Search and records",
                                   icon="search")
        self.test_row = ListRow("Level test", lambda: app.open_screen(routes.PLAN),
                                summary.fitness_level.capitalize() if summary.fitness_level else "Get a personal plan",
                                icon="insights")
        self.day_cards = {number: plan_day_card(
            number, items, number == next_day and not summary.draft,
            on_edit=lambda number=number: app.open_screen(routes.PLAN_DAY, number),
            heading=f"DAY {number}" + (" · NEXT" if number == next_day else "")) for number, items in days.items()}
        self.add_day_button = QuestButton("Add a day" if days else "Build my own plan", icon="add",
                                          on_release=lambda: app.open_screen(routes.PLAN_DAY, len(days) + 1))
        if days:
            plan = [section("My plan", Badge(summary.fitness_level.capitalize()) if summary.fitness_level else None),
                    *self.day_cards.values()]
        else:
            self.create_button = QuestButton("Take the level test", primary=True,
                                             on_release=lambda: app.open_screen(routes.PLAN))
            plan = [empty_state("list", "No plan yet", "Four questions give you a weekly plan.", self.create_button,
                                self.add_day_button)]
        if days and len(days) < MAX_TRAINING_DAYS:
            plan.append(self.add_day_button)
        rebuild(self.content, [Text("Training", theme.HEADLINE, theme.TEXT_PRIMARY), self.start_button, *plan,
                               section("More"), self.library_row, self.test_row])


class LookDialog(Dialog):
    """Changes the skin and the hair with a live picture."""

    CHOICES = (("SKIN", "skin", tuple(character.SKINS)), ("HAIR", "hair_style", character.HAIR_STYLES),
               ("HAIR COLOR", "hair_color", tuple(character.HAIR_COLORS)))

    def __init__(self, summary: Summary, on_saved):
        self.summary, self._on_saved = summary, on_saved
        self.look = {key: summary.settings[key] for _, key, _ in self.CHOICES}
        self.character = CharacterView(size_hint_y=None, height=dp(160))
        self.character.show(summary)
        self.groups = {key: ChipGroup([(value, value.capitalize()) for value in values], self.look[key],
                                      lambda value, key=key: self._choose(key, value)) for _, key, values in self.CHOICES}
        super().__init__("Look", self.character,
                         *(column(caption(name), self.groups[key], spacing=6) for name, key, _ in self.CHOICES),
                         buttons=[("Save", self.save, "primary"), ("Cancel", None, "plain")])

    def _choose(self, key: str, value: str) -> None:
        self.look[key] = value
        self.character.show(self.summary, **self.look)

    def save(self) -> None:
        app = App.get_running_app()
        with app.open_data():
            store.save_settings(app.active_user_id, **self.look)
        self._on_saved()


class HeroScreen(AppScreen):
    """The Character tab: the body grows with the trained muscles and the clothes change with the level."""

    def __init__(self, **kwargs):
        super().__init__(name=HERO.root, **kwargs)
        root, self.content = tab_page()
        self.add_widget(root)
        self.character = CharacterView(size_hint_y=None, height=dp(250))

    def refresh(self) -> None:
        app = App.get_running_app()
        summary = self.summary()
        if summary is None:
            rebuild(self.content, [load_error()])
            return
        self.summary_shown = summary
        if self.character.parent:
            self.character.parent.remove_widget(self.character)
        self.character.show(summary)
        following = gamification.next_stage(summary.level)
        awards = gamification.achievements(summary.history)
        got = sum(value >= item.target for item, value in awards)
        self.awards_row = ListRow("Stages and awards", lambda: app.open_screen(routes.AWARDS),
                                  f"{got} of {len(awards)} awards" + (f" · {following.name} at level {following.first_level}"
                                                                      if following else ""), icon="medal")
        rebuild(self.content, [
            row(Text("Character", theme.HEADLINE, theme.TEXT_PRIMARY),
                IconButton("palette", self.change_look, fill=theme.SURFACE)),
            Panel(self.character, *level_texts(summary, big=True)),
            tile_grid([StatTile(f"{summary.xp:,}", "TOTAL XP", "bolt", theme.PROGRESSION),
                       StatTile(str(len(summary.history)), "WORKOUTS", "dumbbell")]),
            self.awards_row,
            section("Muscles"),
            Panel(column(*(self._muscle(MUSCLE_GROUPS[muscle], xp) for muscle, xp in summary.muscle_xp.items()),
                         spacing=14)),
        ])

    @staticmethod
    def _muscle(name: str, xp: int):
        level, into, needed = gamification.level_progress(xp)
        return column(row(label(name, theme.TEXT_PRIMARY),
                          label(f"Level {level}", theme.TEXT_PRIMARY if xp else theme.TEXT_SECONDARY, halign="right")),
                      LevelBar(into / needed, theme.PRIMARY, height=8), spacing=5)

    def change_look(self) -> LookDialog:
        dialog = LookDialog(self.summary_shown, self.refresh)
        dialog.open()
        return dialog
