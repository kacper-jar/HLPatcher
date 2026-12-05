from patcher.ui.message_page import MessagePage
from patcher.ui.page_route import PageRoute


class AllPatchedPage(MessagePage):
    step = 1
    title_key = "all_patched_title"
    text_key = "all_patched_desc"

    def get_back_page_key(self) -> PageRoute:
        return PageRoute.LIBRARY
