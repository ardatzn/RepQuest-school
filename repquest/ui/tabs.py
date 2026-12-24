"""The Training, Progress and Hero tab roots. Their menu rows come from ``repquest.routes``."""

from __future__ import annotations

from kivy.app import App
from kivy.metrics import dp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import Screen

from repquest import theme
from repquest.navigation import HERO, PROGRESS, TRAINING, Tab
from repquest.routes import MENUS
from repquest.ui.home import fitness_level_text, xp_bar
from repquest.ui.widgets import AvatarSlot, NavRowGroup, Panel, child_page, label, tab_page, title


def _menu_groups(tab: Tab) -> list[NavRowGroup]:
    app = App.get_running_app()
    return [
        NavRowGroup(group.title, [(row.label, lambda screen=row.screen: app.open_screen(screen)) for row in group.rows])
        for group in MENUS[tab.key]
    ]


class MenuScreen(Screen):
    """A tab root with a headline and its menu groups, like the original Training and Progress tabs."""

    tab: Tab

    def __init__(self, **kwargs):
        kwargs.setdefault("name", self.tab.root)
        super().__init__(**kwargs)
        root, content = tab_page(self.tab.label)
        self.add_widget(root)
        self.groups = _menu_groups(self.tab)
        for group in self.groups:
            content.add_widget(group)


class TrainingScreen(MenuScreen):
    tab = TRAINING


class ProgressScreen(MenuScreen):
    tab = PROGRESS


class HeroScreen(Screen):
    """The Hero tab, laid out like the original Avatar Studio root: the large avatar, the game level, then the menu."""

    def __init__(self, **kwargs):
        kwargs.setdefault("name", HERO.root)
        super().__init__(**kwargs)
        root, content, self.top_bar = child_page("HERO")
        self.add_widget(root)

        avatar_box = AnchorLayout(size_hint_y=None, height=dp(200))
        self.avatar = AvatarSlot(200)
        avatar_box.add_widget(self.avatar)
        content.add_widget(avatar_box)

        facts = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2))
        self.level_text = title("", theme.PROGRESSION, halign="center")
        self.stage_text = label("", theme.TEXT_PRIMARY, halign="center")
        self.fitness_text = label("", theme.TEXT_BODY, halign="center")
        for text in (self.level_text, self.stage_text, self.fitness_text):
            facts.add_widget(text)
        facts.bind(minimum_height=facts.setter("height"))
        content.add_widget(facts)

        self.xp_card = Panel()
        content.add_widget(self.xp_card)

        self.groups = _menu_groups(HERO)
        for group in self.groups:
            content.add_widget(group)

    def on_pre_enter(self, *_args) -> None:
        """Show the saved progress of the active profile."""
        summary = App.get_running_app().summary()
        self.avatar.set_look(summary.look.colors, summary.look.rows)
        self.level_text.text = f"Game level {summary.game_level}"
        self.stage_text.text = summary.look.name
        self.fitness_text.text = f"Fitness level: {fitness_level_text(summary)}"
        self.xp_card.clear_widgets()
        self.xp_card.add_widget(xp_bar(summary))
