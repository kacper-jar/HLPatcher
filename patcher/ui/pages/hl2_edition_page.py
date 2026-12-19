import customtkinter as ctk
from patcher.core import Component, Game, Planner
from patcher.ui.base_page import BasePage
from patcher.ui.page_route import PageRoute
from patcher.ui.widgets import WARNING, Card, Hint

COMPLETE = "half-life-2-complete"
CLASSIC = "half-life-2"
REPLACED_BY_COMPLETE = {"half-life-2", "half-life-2-lost-coast", "half-life-2-episodic", "half-life-source"}


class Hl2EditionPage(BasePage):
    step = 2

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        t = self._app.i18n.t

        Hint(self, t("hl2_edition_hint")).pack(pady=(0, 10))

        self._edition_var = ctk.StringVar(value=COMPLETE)
        editions = Card(self)
        editions.add_radio(t("hl2_edition_complete"), self._edition_var, COMPLETE)
        editions.add_note(t("hl2_edition_complete_desc"))
        self._classic_radio = editions.add_radio(t("hl2_edition_classic"), self._edition_var, CLASSIC)
        editions.add_note(t("hl2_edition_classic_desc"))
        if self._complete_patched(self._app.context.detected_games):
            self._classic_radio.configure(state="disabled")
            editions.add_text(t("hl2_edition_complete_patched"))

        note = Card(self)
        note.add_title(t("hl2_edition_note_title"), color=WARNING)
        note.add_text(t("hl2_edition_note_desc"))

    @staticmethod
    def version_without_asking(games: list[Game]) -> str | None:
        if Hl2EditionPage._complete_patched(games) and not Hl2EditionPage._hidden_by_complete(games):
            return COMPLETE
        return None

    @staticmethod
    def _complete_patched(games: list[Game]) -> bool:
        return any(not component.needs_patch for game in games if game.id == COMPLETE for component in game.components)

    @staticmethod
    def _hidden_by_complete(games: list[Game]) -> list[Component]:
        kept = {component.id for game in Hl2EditionPage.games_for_version(games, COMPLETE)
                for component in game.components}
        return [component for game in games for component in game.components
                if component.id not in kept | REPLACED_BY_COMPLETE]

    @staticmethod
    def games_for_version(games: list[Game], version: str) -> list[Game]:
        return Planner(games).without_game(CLASSIC if version == COMPLETE else COMPLETE)

    def on_leave(self):
        self._app.context.games = self.games_for_version(self._app.context.detected_games, self._edition_var.get())

    def get_title(self) -> str:
        return self._app.i18n.t("hl2_edition_title")

    def get_next_page_key(self) -> PageRoute:
        return PageRoute.SELECTION

    def get_back_page_key(self) -> PageRoute:
        return PageRoute.LIBRARY
