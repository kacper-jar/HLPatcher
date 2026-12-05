from patcher.ui.message_page import MessagePage
from patcher.ui.page_route import PageRoute


class NoGamesPage(MessagePage):
    step = 1
    title_key = "no_games_title"
    text_key = "no_games_desc"

    def get_back_page_key(self) -> PageRoute:
        return PageRoute.LIBRARY
