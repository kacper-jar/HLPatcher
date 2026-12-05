import webbrowser
import customtkinter as ctk
import patcher
from patcher.core import DONATE_URL, THANKS_URL, TRANSLATE_URL
from patcher.ui.base_page import BasePage
from patcher.ui.page_route import PageRoute
from patcher.ui.widgets import MUTED, ROW_TEXT_WIDTH, SPONSOR_BUTTON, Card


class WelcomePage(BasePage):
    shows_logo = True

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        t = self._app.i18n.t

        about = Card(self)
        about.add_title(t("welcome_about_title"))
        about.add_text(t("welcome_about_desc"), color=MUTED)

        for title_key, desc_key, button_key, url in [
            ("welcome_translations_title", "welcome_translations_desc", "welcome_translations_btn", TRANSLATE_URL),
            ("welcome_credits_title", "welcome_credits_desc", "welcome_credits_btn", THANKS_URL),
        ]:
            row = Card(self, text_width=ROW_TEXT_WIDTH)
            row.add_title(t(title_key))
            row.add_text(t(desc_key), color=MUTED)
            row.add_action(t(button_key), lambda link=url: webbrowser.open(link))

        sponsor = Card(self, text_width=ROW_TEXT_WIDTH)
        sponsor.add_title(t("welcome_sponsor_title"))
        sponsor.add_action("Buy Me a Coffee", lambda: webbrowser.open(DONATE_URL), **SPONSOR_BUTTON)

    def get_title(self) -> str:
        return self._app.i18n.t("welcome_title", version=patcher.__version__)

    def show_back_button(self) -> bool:
        return False

    def get_next_page_key(self) -> PageRoute:
        return PageRoute.LIBRARY

    def get_custom_footer_widget(self, parent: ctk.CTkFrame) -> ctk.CTkFrame | None:
        frame = ctk.CTkFrame(parent, fg_color="transparent")

        lang_names = [self._app.i18n.get_language_name(code) for code in self._app.i18n.available_langs]
        current_name = self._app.i18n.get_language_name(self._app.i18n.current_lang)

        dropdown = ctk.CTkOptionMenu(
            frame,
            values=lang_names,
            width=120,
            command=self._on_lang_selected
        )
        dropdown.set(current_name)
        dropdown.pack(expand=True)
        return frame

    def _on_lang_selected(self, selected_name: str):
        for code in self._app.i18n.available_langs:
            if self._app.i18n.get_language_name(code) == selected_name:
                self._app.i18n.set_language(code)
                break
