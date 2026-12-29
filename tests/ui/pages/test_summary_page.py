import customtkinter as ctk
import pytest

from patcher.core import PatchMode, Requirements
from patcher.ui import PageRoute
from patcher.ui.pages import SummaryPage
from tests.helpers import AVAILABLE_SPACE, texts, widgets


@pytest.mark.parametrize(("options", "debug", "space", "shown"), [
    ({}, False, "2.1", ["options_mode_latest", "options_backup_title", "summary_none"]),
    ({"create_backup": True, "compress_backup": True, "patch_mode": PatchMode.STABLE}, False, "5.1",
     ["options_mode_stable", "options_backup_title", "options_backup_check", "options_backup_compress"]),
    ({"create_backup": True, "keep_working_dir": True, "suppress_warnings": False}, True, "5.1",
     ["options_mode_latest", "options_backup_title", "options_backup_check",
      "options_debug_title", "options_debug_keep_folder"]),
], ids=["without-backup", "compressed-backup", "debug"])
def test_summary_shows_the_games_estimates_and_options(make_page, app, library_games, mocker, options, debug, space,
                                                       shown):
    mocker.patch("patcher.ui.pages.summary_page.Patcher.backup_space", return_value=1_500_000_000)
    app.app_config.debug = debug
    app.context.selected_components = [library_games["half-life"], library_games["half-life-2"]]
    for name, value in options.items():
        setattr(app.settings, name, value)
    page = make_page(SummaryPage)

    page.on_enter()
    page.on_enter()

    assert texts(page) == ["summary_games", "Half-Life (nillerusr/source-engine)",
                           "Half-Life 2 (nillerusr/source-engine)", "summary_time", "summary_time_est mins=12",
                           "summary_space", f"summary_space_est gb={space}", *AVAILABLE_SPACE,
                           "options_mode_title", *shown]


def test_summary_goes_back_to_the_downgrade_page_when_there_was_one(make_page, downgrade_files):
    assert make_page(SummaryPage).get_back_page_key() == PageRoute.DOWNGRADE


def test_summary_leaves_out_the_games_without_a_patch(make_page, app, library_games):
    half_life_2 = library_games["half-life-2"]
    half_life_2.patch.requires = Requirements(installed=["day-of-defeat-source"])
    app.context.selected_components = [library_games["half-life"], half_life_2]
    page = make_page(SummaryPage)

    page.on_enter()

    assert texts(page)[:3] == ["summary_games", "Half-Life (nillerusr/source-engine)", "summary_time"]


def test_summary_page_labels_use_wraplength(make_page, app, library_games):
    app.context.selected_components = [library_games["half-life"]]
    page = make_page(SummaryPage)
    page.on_enter()
    labels = widgets(page, ctk.CTkLabel)
    assert labels
    assert all(label.cget("wraplength") > 0 for label in labels)
