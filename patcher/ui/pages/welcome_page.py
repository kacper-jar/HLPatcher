import customtkinter as ctk
import patcher
from patcher.core import DONATE_URL, THANKS_URL, TRANSLATE_URL
from patcher.ui.base_page import BasePage
from patcher.ui.page_route import PageRoute
from patcher.ui.widgets import SPONSOR, SPONSOR_BUTTON, Card


class WelcomePage(BasePage):
    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        t = self._app.i18n.t

        about = Card(self)
        about.add_title(t("welcome_about_title"))
        about.add_text(t("welcome_about_desc"))

        translations = Card(self)
        translations.add_title(t("welcome_translations_title"))
        translations.add_text(t("welcome_translations_desc"))
        translations.add_button(t("welcome_translations_btn"), self._open_translation_site)

        credits = Card(self)
        credits.add_title(t("welcome_credits_title"))
        credits.add_text(t("welcome_credits_desc"))
        credits.add_button(t("welcome_credits_btn"), self._open_credits_site)

        sponsor = Card(self)
        sponsor.add_title(t("welcome_sponsor_title"), color=SPONSOR)
        sponsor.add_button("Buy Me a Coffee", self._open_sponsor_site, **SPONSOR_BUTTON)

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

    def _open_translation_site(self):
        import webbrowser
        webbrowser.open(TRANSLATE_URL)

    def _open_credits_site(self):
        import webbrowser
        webbrowser.open(THANKS_URL)

    def _open_sponsor_site(self):
        import webbrowser
        webbrowser.open(DONATE_URL)
