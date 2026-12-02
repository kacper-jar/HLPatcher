import customtkinter as ctk
from patcher.core import Planner
from patcher.ui.base_page import BasePage
from patcher.ui.page_route import PageRoute

COMPLETE = "half-life-2-complete"
CLASSIC = "half-life-2"


class Hl2EditionPage(BasePage):
    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        hint_label = ctk.CTkLabel(
            self,
            text=self._app.i18n.t("hl2_edition_hint"),
            justify="center",
            font=ctk.CTkFont(size=12),
            wraplength=350,
        )
        hint_label.pack(pady=(0, 10))

        edition_frame = ctk.CTkFrame(self, fg_color="gray20", corner_radius=8)
        edition_frame.pack(fill="x", padx=20, pady=10)

        self._edition_var = ctk.StringVar(value=COMPLETE)

        for edition, title_key, desc_key in [
            (COMPLETE, "hl2_edition_complete", "hl2_edition_complete_desc"),
            (CLASSIC, "hl2_edition_classic", "hl2_edition_classic_desc"),
        ]:
            radio = ctk.CTkRadioButton(
                edition_frame,
                text=self._app.i18n.t(title_key),
                variable=self._edition_var,
                value=edition,
            )
            radio.pack(fill="x", padx=15, pady=(10, 2) if edition == COMPLETE else 2)

            desc = ctk.CTkLabel(
                edition_frame,
                text=self._app.i18n.t(desc_key),
                font=ctk.CTkFont(size=11),
                text_color="gray60",
                anchor="w",
                wraplength=320,
                justify="left",
            )
            desc.pack(fill="x", padx=35, pady=(0, 5) if edition == COMPLETE else (0, 10))

        note_frame = ctk.CTkFrame(self, fg_color="gray20", corner_radius=8)
        note_frame.pack(fill="x", padx=20, pady=10)

        note_title = ctk.CTkLabel(
            note_frame,
            text=self._app.i18n.t("hl2_edition_note_title"),
            font=ctk.CTkFont(weight="bold"),
            text_color="#f39c12",
            anchor="w",
            wraplength=320,
            justify="left",
        )
        note_title.pack(fill="x", padx=15, pady=(10, 0))

        note_label = ctk.CTkLabel(
            note_frame,
            text=self._app.i18n.t("hl2_edition_note_desc"),
            anchor="w",
            wraplength=320,
            justify="left",
        )
        note_label.pack(fill="x", padx=15, pady=(2, 10))

    def on_leave(self):
        dropped = CLASSIC if self._edition_var.get() == COMPLETE else COMPLETE
        self._app.context.games = Planner(self._app.context.detected_games).without_game(dropped)

    def get_title(self) -> str:
        return self._app.i18n.t("hl2_edition_title")

    def get_next_page_key(self) -> PageRoute:
        return PageRoute.SELECTION

    def get_back_page_key(self) -> PageRoute:
        return PageRoute.LIBRARY
