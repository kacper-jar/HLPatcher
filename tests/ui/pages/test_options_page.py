import customtkinter as ctk
import pytest

from patcher.core import PatchMode
from patcher.ui.pages import OptionsPage
from tests.helpers import find, texts


def choose_stable_without_backup(page):
    find(page, ctk.CTkRadioButton, "options_mode_stable").invoke()
    find(page, ctk.CTkCheckBox, "options_backup_compress").toggle()
    find(page, ctk.CTkCheckBox, "options_backup_check").toggle()


def choose_compressed_backup(page):
    find(page, ctk.CTkCheckBox, "options_backup_compress").toggle()


@pytest.mark.parametrize(("choose", "expected", "compress_state"), [
    (lambda page: None, (PatchMode.LATEST, True, False), "normal"),
    (choose_compressed_backup, (PatchMode.LATEST, True, True), "normal"),
    (choose_stable_without_backup, (PatchMode.STABLE, False, False), "disabled"),
], ids=["defaults", "compressed-backup", "stable-without-backup"])
def test_options_save_the_patch_mode_and_backup_choice(make_page, app, choose, expected, compress_state):
    page = make_page(OptionsPage)
    choose(page)

    page.on_leave()

    assert (app.settings.patch_mode, app.settings.create_backup, app.settings.compress_backup) == expected
    assert find(page, ctk.CTkCheckBox, "options_backup_compress").cget("state") == compress_state


def test_debug_options_only_show_in_debug_mode(make_page):
    assert "options_debug_title" not in texts(make_page(OptionsPage))


def test_debug_options_start_checked_and_are_saved(make_page, app):
    app.app_config.debug = True
    app.settings.keep_working_dir = True
    page = make_page(OptionsPage)
    page.on_leave()
    assert (app.settings.keep_working_dir, app.settings.suppress_warnings) == (True, True)

    find(page, ctk.CTkCheckBox, "options_debug_keep_folder").toggle()
    find(page, ctk.CTkCheckBox, "options_debug_suppress_warnings").toggle()
    page.on_leave()

    assert (app.settings.keep_working_dir, app.settings.suppress_warnings) == (False, False)
