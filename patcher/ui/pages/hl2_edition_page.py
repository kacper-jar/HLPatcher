import customtkinter as ctk
from patcher.core import Planner
from patcher.ui.base_page import BasePage
from patcher.ui.page_route import PageRoute
from patcher.ui.widgets import WARNING, Card, Hint

COMPLETE = "half-life-2-complete"
CLASSIC = "half-life-2"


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
        editions.add_radio(t("hl2_edition_classic"), self._edition_var, CLASSIC)
        editions.add_note(t("hl2_edition_classic_desc"))

        note = Card(self)
        note.add_title(t("hl2_edition_note_title"), color=WARNING)
        note.add_text(t("hl2_edition_note_desc"))

    def on_leave(self):
        dropped = CLASSIC if self._edition_var.get() == COMPLETE else COMPLETE
        self._app.context.games = Planner(self._app.context.detected_games).without_game(dropped)

    def get_title(self) -> str:
        return self._app.i18n.t("hl2_edition_title")

    def get_next_page_key(self) -> PageRoute:
        return PageRoute.SELECTION

    def get_back_page_key(self) -> PageRoute:
        return PageRoute.LIBRARY
