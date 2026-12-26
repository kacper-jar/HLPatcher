import customtkinter as ctk
import pytest

from patcher.core import UpdateInfo
from patcher.ui.pages import UpdateAvailablePage
from tests.helpers import find, texts

RELEASE_URL = "https://github.com/kacper-jar/HLPatcher/releases/tag/3.3.0"


@pytest.mark.parametrize(("info", "version_texts", "url"), [
    (UpdateInfo("3.3.0", True, RELEASE_URL), ["update_latest_version version=3.3.0"], RELEASE_URL),
    (None, [], "https://github.com/kacper-jar/HLPatcher/releases"),
], ids=["with-release", "without-release"])
def test_update_page_shows_the_new_version_and_opens_its_release(make_page, app, mocker, info, version_texts, url):
    app.update_info = info
    opened = mocker.patch("webbrowser.open")
    page = make_page(UpdateAvailablePage)

    find(page, ctk.CTkButton, "update_btn").invoke()

    assert [text for text in texts(page) if text.startswith("update_latest_version")] == version_texts
    opened.assert_called_once_with(url)
