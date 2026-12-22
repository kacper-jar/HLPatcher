from typing import TYPE_CHECKING
import customtkinter as ctk

from patcher.ui.page_route import PageRoute

if TYPE_CHECKING:
    from patcher.app import App


class BasePage(ctk.CTkFrame):
    step: int | None = None
    shows_logo = False

    def __init__(self, parent, app: "App", **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self._app = app

    def get_title(self) -> str:
        raise NotImplementedError(f"{type(self).__name__} has no title")

    def on_enter(self):
        pass

    def on_leave(self):
        pass

    def can_go_next(self) -> bool:
        return True

    def can_go_back(self) -> bool:
        return True

    def get_next_page_key(self) -> PageRoute | None:
        return None

    def get_back_page_key(self) -> PageRoute | None:
        return None

    def show_back_button(self) -> bool:
        return True

    def show_next_button(self) -> bool:
        return True

    def get_next_button_text(self) -> str:
        return self._app.i18n.t("btn_next")

    def get_custom_footer_widget(self, parent: ctk.CTkFrame) -> ctk.CTkFrame | None:
        return None
