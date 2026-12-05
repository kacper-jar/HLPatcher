from patcher.ui.message_page import MessagePage
from patcher.ui.page_route import PageRoute


class Hl2RequiredPage(MessagePage):
    step = 2
    title_key = "hl2_required_title"
    text_key = "hl2_required_text"

    def get_back_page_key(self) -> PageRoute:
        return PageRoute.SELECTION
