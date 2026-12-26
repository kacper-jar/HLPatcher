import customtkinter as ctk
from patcher.core import HL2_CLASSIC, HL2_COMPLETE, Planner
from patcher.ui.base_page import BasePage
from patcher.ui.page_route import PageRoute
from patcher.ui.widgets import WARNING, Card, Hint


class Hl2EditionPage(BasePage):
    step = 2

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        t = self._app.i18n.t

        Hint(self, t("hl2_edition_hint")).pack(pady=(0, 10))

        self._edition_var = ctk.StringVar(value=HL2_COMPLETE)
        editions = Card(self)
        editions.add_radio(t("hl2_edition_complete"), self._edition_var, HL2_COMPLETE)
        editions.add_note(t("hl2_edition_complete_desc"))
        self._classic_radio = editions.add_radio(t("hl2_edition_classic"), self._edition_var, HL2_CLASSIC)
        editions.add_note(t("hl2_edition_classic_desc"))
        if Planner(self._app.context.detected_games).is_complete_patched():
            self._classic_radio.configure(state="disabled")
            editions.add_text(t("hl2_edition_complete_patched"))

        note = Card(self)
        note.add_title(t("hl2_edition_note_title"), color=WARNING)
        note.add_text(t("hl2_edition_note_desc"))

    def on_leave(self):
        context = self._app.context
        context.games = Planner(context.detected_games).games_for_edition(self._edition_var.get())

    def get_title(self) -> str:
        return self._app.i18n.t("hl2_edition_title")

    def get_next_page_key(self) -> PageRoute:
        return PageRoute.SELECTION

    def get_back_page_key(self) -> PageRoute:
        return PageRoute.LIBRARY
