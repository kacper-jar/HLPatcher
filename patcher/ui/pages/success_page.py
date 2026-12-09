from patcher.ui.base_page import BasePage
from patcher.ui.widgets import WARNING, Card, Message


class SuccessPage(BasePage):
    step = 5

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        launch = Card(self)
        launch.add_title(self._app.i18n.t("success_launch_title"))
        launch.add_text(self._app.i18n.t("success_launch_text"))

        warning = Card(self)
        warning.add_title(self._app.i18n.t("success_warning_title"), color=WARNING)
        warning.add_text(self._app.i18n.t("success_warning_text"))

        repatch = Card(self)
        repatch.add_title(self._app.i18n.t("success_repatch_title"), color=WARNING)
        repatch.add_text(self._app.i18n.t("success_repatch_text"))

        Message(self, self._app.i18n.t("success_enjoy")).pack(pady=10)

    def get_title(self) -> str:
        return self._app.i18n.t("success_title")

    def show_back_button(self) -> bool:
        return False

    def show_next_button(self) -> bool:
        return False
