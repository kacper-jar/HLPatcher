from patcher.ui.base_page import BasePage
from patcher.ui.widgets import Message


class MessagePage(BasePage):
    title_key = ""
    text_key = ""

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)
        Message(self, self._app.i18n.t(self.text_key)).pack(pady=10)

    def get_title(self) -> str:
        return self._app.i18n.t(self.title_key)

    def show_next_button(self) -> bool:
        return False
