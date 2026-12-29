import hashlib

import customtkinter as ctk
import pytest

from patcher.core import GuideConfig, GuideStepConfig
from patcher.ui import BaseGuideWindow
from patcher.ui.base_page import BasePage
from patcher.ui.pages import DowngradePage
from patcher.ui.widgets import CommandBox
from tests.helpers import find, run_until, sha256, texts, widgets


def downgrade(files, **contents):
    for name, (path, content) in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents.get(name, content))


def status(status_bar):
    [label] = widgets(status_bar, ctk.CTkLabel)
    return label.cget("text")


def make_unreadable(files):
    downgrade(files)
    files["hl2"][0].chmod(0)


@pytest.fixture
def open_downgrade_page(make_page, tk_root):
    def open_page():
        page = make_page(DowngradePage)
        status_bar = page.get_custom_footer_widget(ctk.CTkFrame(tk_root))
        page.on_enter()
        return page, status_bar

    return open_page


def test_downgrade_shows_a_card_per_group_of_selected_components(open_downgrade_page, downgrade_files):
    page, _ = open_downgrade_page()
    page.on_enter()

    assert texts(page) == ["Half-Life 2downgrade_group_others count=1", "Half-Life 2: Deathmatch"]
    assert [button.cget("text") for button in widgets(page, ctk.CTkButton)] == ["downgrade_guide_btn"] * 2


def test_downgrade_includes_a_needed_game_that_is_not_selected(open_downgrade_page, downgrade_files, app):
    app.context.selected_components = app.context.games[1].components

    page, _ = open_downgrade_page()

    assert texts(page) == ["Half-Life 2", "Half-Life 2: Deathmatch"]


@pytest.mark.parametrize(("prepare", "expected_status", "enabled", "card_buttons"), [
    (lambda files: None, "downgrade_status_remaining count=3", False, ["downgrade_guide_btn"] * 2),
    (lambda files: downgrade(files, hl2=b"patched client"), "downgrade_status_remaining count=1", False,
     ["downgrade_guide_btn", "downgraded_success_btn"]),
    (make_unreadable, "downgrade_status_remaining count=1", False, ["downgrade_guide_btn", "downgraded_success_btn"]),
    (downgrade, "downgrade_status_all", True, ["downgraded_success_btn"] * 2),
], ids=["nothing-downgraded", "wrong-version", "unreadable", "all-downgraded"])
def test_downgrade_lets_you_continue_only_once_every_file_matches(open_downgrade_page, downgrade_files, tk_root, app,
                                                                  prepare, expected_status, enabled, card_buttons):
    prepare(downgrade_files)
    page, status_bar = open_downgrade_page()

    assert run_until(tk_root, lambda: status(status_bar) != "")

    assert (status(status_bar), app.footer.next_enabled) == (expected_status, enabled)
    assert [button.cget("text") for button in widgets(page, ctk.CTkButton)] == card_buttons


def test_downgrade_notices_the_files_as_soon_as_they_match(open_downgrade_page, downgrade_files, tk_root, app):
    _, status_bar = open_downgrade_page()
    assert run_until(tk_root, lambda: status(status_bar) != "")

    downgrade(downgrade_files)

    assert run_until(tk_root, lambda: app.footer.next_enabled is True, timeout=3)
    assert status(status_bar) == "downgrade_status_all"


def test_downgrade_reuses_hash_until_file_changes(tmp_path, mocker):
    mocker.patch.object(BasePage, "__init__", return_value=None)
    page = DowngradePage(None, None)
    path = tmp_path / "client.dylib"
    path.write_bytes(b"old")
    expected = sha256(b"new")
    digest = mocker.spy(hashlib, "file_digest")

    assert not page._matches_requirement(path, expected)
    assert not page._matches_requirement(path, expected)
    assert digest.call_count == 1

    path.write_bytes(b"new")
    assert page._matches_requirement(path, expected)
    assert page._matches_requirement(path, expected)
    assert digest.call_count == 2

    path.unlink()
    assert not page._matches_requirement(path, expected)
    assert digest.call_count == 2


def test_leaving_the_downgrade_page_stops_checking(open_downgrade_page, downgrade_files, tk_root, app):
    page, status_bar = open_downgrade_page()
    assert run_until(tk_root, lambda: status(status_bar) != "")
    page.on_leave()

    downgrade(downgrade_files)
    run_until(tk_root, lambda: False, timeout=1.3)

    assert app.footer.next_enabled is False


def test_downgrade_guide_button_opens_the_guide_of_its_group(open_downgrade_page, downgrade_files, guides, mocker):
    guides["hl2"] = GuideConfig("guide_hl2_title", [GuideStepConfig(
        "guide_hl2_step1_title", "guide_hl2_step1_desc", step_command="download_depot 220 221 5555555555555555555",
        step_button_text="guide_open_console", step_button_url="steam://open/console",
    )])
    copied = mocker.patch.object(CommandBox, "clipboard_append")
    mocker.patch.object(CommandBox, "clipboard_clear")
    opened = mocker.patch("webbrowser.open")
    page, _ = open_downgrade_page()
    hl2_button, deathmatch_button = widgets(page, ctk.CTkButton)

    deathmatch_button.invoke()
    assert widgets(page, BaseGuideWindow) == []
    hl2_button.invoke()
    [guide] = widgets(page, BaseGuideWindow)
    find(guide, ctk.CTkButton, "btn_copy").invoke()
    find(guide, ctk.CTkButton, "guide_open_console").invoke()

    assert guide.title() == "guide_hl2_title"
    assert texts(guide) == ["guide_hl2_title", "guide_hl2_step1_title", "guide_hl2_step1_desc"]
    copied.assert_called_once_with("download_depot 220 221 5555555555555555555")
    opened.assert_called_once_with("steam://open/console")


def test_downgrade_guide_button_brings_back_the_open_guide(open_downgrade_page, downgrade_files, guides, mocker):
    guides["hl2"] = GuideConfig("guide_hl2_title", [GuideStepConfig("guide_hl2_step1_title", "guide_hl2_step1_desc")])
    lifted = mocker.spy(BaseGuideWindow, "lift")
    page, _ = open_downgrade_page()
    hl2_button, _ = widgets(page, ctk.CTkButton)

    hl2_button.invoke()
    [guide] = widgets(page, BaseGuideWindow)
    hl2_button.invoke()

    assert widgets(page, BaseGuideWindow) == [guide]
    lifted.assert_called_once_with(guide)

    guide.destroy()
    hl2_button.invoke()

    [reopened] = widgets(page, BaseGuideWindow)
    assert reopened is not guide


def test_downgrade_page_labels_use_wraplength(open_downgrade_page, downgrade_files):
    page, status_bar = open_downgrade_page()
    labels = [label for label in widgets(page, ctk.CTkLabel) if label.cget("text")]
    labels += widgets(status_bar, ctk.CTkLabel)
    assert labels
    assert all(label.cget("wraplength") > 0 for label in labels)


def test_guide_window_labels_use_wraplength(tk_root, app):
    window = BaseGuideWindow(tk_root, app, title="Guide Title")
    window.add_step("step_title", "step_desc")
    labels = [label for label in widgets(window.content_frame, ctk.CTkLabel) if label.cget("text")]
    assert labels
    assert all(label.cget("wraplength") > 0 for label in labels)
    window.destroy()
