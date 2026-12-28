import customtkinter as ctk
import pytest

from patcher.ui import PageRoute
from patcher.ui.pages import (AllPatchedPage, DowngradePage, FailurePage, Hl2EditionPage, Hl2RequiredPage, LibraryPage,
                              LimitationsPage, NoGamesPage, OptionsPage, PatchesPage, ProgressPage, SelectionPage,
                              SuccessPage, SummaryPage, UpdateAvailablePage, WelcomePage)
from tests.helpers import widgets

NAVIGATION = [
    (WelcomePage, False, True, PageRoute.LIBRARY, None),
    (UpdateAvailablePage, True, True, PageRoute.LIBRARY, PageRoute.WELCOME),
    (LibraryPage, True, True, PageRoute.SELECTION, PageRoute.WELCOME),
    (NoGamesPage, True, False, None, PageRoute.LIBRARY),
    (AllPatchedPage, True, False, None, PageRoute.LIBRARY),
    (Hl2EditionPage, True, True, PageRoute.SELECTION, PageRoute.LIBRARY),
    (SelectionPage, True, True, PageRoute.PATCHES, PageRoute.LIBRARY),
    (PatchesPage, True, True, PageRoute.OPTIONS, PageRoute.SELECTION),
    (Hl2RequiredPage, True, False, None, PageRoute.SELECTION),
    (OptionsPage, True, True, PageRoute.LIMITATIONS, PageRoute.PATCHES),
    (LimitationsPage, True, True, PageRoute.SUMMARY, PageRoute.OPTIONS),
    (DowngradePage, True, True, PageRoute.SUMMARY, PageRoute.LIMITATIONS),
    (SummaryPage, True, True, PageRoute.PROGRESS, PageRoute.LIMITATIONS),
    (ProgressPage, False, False, None, None),
    (SuccessPage, False, False, None, None),
    (FailurePage, False, False, None, None),
]


@pytest.mark.parametrize(("page_class", "back", "forward", "next_key", "back_key"), NAVIGATION,
                         ids=[row[0].__name__ for row in NAVIGATION])
def test_each_page_has_its_place_in_the_flow(make_page, page_class, back, forward, next_key, back_key):
    page = make_page(page_class)

    assert (page.show_back_button(), page.show_next_button(), page.get_next_page_key(),
            page.get_back_page_key()) == (back, forward, next_key, back_key)


@pytest.mark.parametrize("page_class", [
    AllPatchedPage,
    FailurePage,
    Hl2RequiredPage,
    LibraryPage,
    LimitationsPage,
    NoGamesPage,
    OptionsPage,
    PatchesPage,
    ProgressPage,
    SelectionPage,
    SuccessPage,
    UpdateAvailablePage,
    WelcomePage,
])
def test_all_text_labels_on_page_use_wraplength(make_page, page_class):
    page = make_page(page_class)
    labels = [label for label in widgets(page, ctk.CTkLabel) if label.cget("text")]
    assert labels
    assert all(label.cget("wraplength") > 0 for label in labels)
