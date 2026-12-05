import webbrowser
from patcher.core import ISSUES_URL, Planner
from patcher.ui.base_page import BasePage
from patcher.ui.page_route import PageRoute
from patcher.ui.widgets import WARNING, Card


class LimitationsPage(BasePage):
    step = 4

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        t = self._app.i18n.t

        multiplayer = Card(self)
        multiplayer.add_title(t("limitations_multiplayer_title"), color=WARNING)
        multiplayer.add_text(t("limitations_multiplayer_desc"))

        singleplayer = Card(self)
        singleplayer.add_title(t("limitations_singleplayer_title"), color=WARNING)
        singleplayer.add_text(t("limitations_singleplayer_desc"))

        issues = Card(self)
        issues.add_title(t("limitations_issues_title"))
        issues.add_button(t("limitations_issues_btn"), self._open_issues_site)

    def get_title(self) -> str:
        return self._app.i18n.t("limitations_title")

    def get_next_page_key(self) -> PageRoute:
        return PageRoute.CHECK_DOWNGRADE

    def get_back_page_key(self) -> PageRoute:
        return PageRoute.OPTIONS

    def get_next_button_text(self) -> str:
        context = self._app.context
        needs_downgrade = Planner(context.games).find_components_to_downgrade(context.selected_components)
        return self._app.i18n.t("btn_next") if needs_downgrade else self._app.i18n.t("btn_patch")

    def _open_issues_site(self):
        webbrowser.open(ISSUES_URL)
