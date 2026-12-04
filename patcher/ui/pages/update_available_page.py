import webbrowser
import customtkinter as ctk
from patcher.core import RELEASES_URL
from patcher.ui.base_page import BasePage
from patcher.ui.page_route import PageRoute
from patcher.ui.widgets import SUCCESS_BUTTON, Message, Note, Status


class UpdateAvailablePage(BasePage):
    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        Message(self, self._app.i18n.t("update_msg")).pack(pady=(40, 20))

        if self._app.update_info:
            version_text = self._app.i18n.t("update_latest_version", version=self._app.update_info.latest_version)
            Status(self, version_text).pack(pady=(0, 20))

        self.github_button = ctk.CTkButton(
            self,
            text=self._app.i18n.t("update_btn"),
            command=self._open_github,
            **SUCCESS_BUTTON,
        )
        self.github_button.pack(pady=20)

        Note(self, self._app.i18n.t("update_skip")).pack(side="bottom", pady=20)

    def _open_github(self):
        url = (
            self._app.update_info.release_url
            if self._app.update_info
            else RELEASES_URL
        )
        webbrowser.open(url)

    def get_title(self) -> str:
        return self._app.i18n.t("update_title")

    def get_next_page_key(self) -> PageRoute:
        return PageRoute.LIBRARY

    def get_next_button_text(self) -> str:
        return self._app.i18n.t("btn_proceed")

    def show_back_button(self) -> bool:
        return True

    def get_back_page_key(self) -> PageRoute:
        return PageRoute.WELCOME
