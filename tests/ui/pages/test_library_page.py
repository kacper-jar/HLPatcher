from pathlib import Path

import customtkinter as ctk
import pytest

from patcher.ui.pages import LibraryPage
from patcher.ui.widgets import ListRow
from tests.helpers import find, texts, widgets


def path_entry(page):
    [entry] = widgets(page, ctk.CTkEntry)
    return entry


def type_path(page, path):
    path_entry(page).delete(0, "end")
    path_entry(page).insert(0, str(path))


def listed(page):
    return [texts(row) for row in widgets(page, ListRow) if row.winfo_manager()]


def remove(page, path):
    row = next(row for row in widgets(page, ListRow) if str(path) in texts(row))
    find(row, ctk.CTkButton, "library_remove_btn").invoke()


@pytest.fixture
def steam_libraries(mocker):
    libraries = []
    mocker.patch("patcher.ui.pages.library_page.SteamLibraries.find", return_value=libraries)
    return libraries


@pytest.fixture
def library_page(make_page, steam_libraries):
    page = make_page(LibraryPage)
    page.on_enter()
    return page


def test_library_lists_the_steam_libraries(library_page, steam_libraries, app):
    steam_libraries += [Path("/Users/gordon/Steam/steamapps/common"), Path("/Volumes/Games/steamapps/common")]

    library_page.on_enter()

    assert listed(library_page) == [["/Users/gordon/Steam/steamapps/common", "library_detected"],
                                    ["/Volumes/Games/steamapps/common", "library_detected"]]
    assert app.footer.next_enabled is True
    assert library_page.can_go_next() is True
    library_page.on_leave()
    assert app.context.games_folders == steam_libraries


def test_library_adds_a_typed_folder_to_the_list(library_page, steam_libraries, app, tmp_path):
    assert "library_empty" in texts(library_page)
    assert app.footer.next_enabled is False

    type_path(library_page, tmp_path)
    find(library_page, ctk.CTkButton, "library_add_btn").invoke()

    assert listed(library_page) == [[str(tmp_path)]]
    assert path_entry(library_page).get() == ""
    assert app.footer.next_enabled is True

    steam_libraries.append(Path("/Volumes/Games/steamapps/common"))
    library_page.on_enter()

    assert listed(library_page) == [["/Volumes/Games/steamapps/common", "library_detected"], [str(tmp_path)]]


def test_library_keeps_a_library_removed_until_it_is_added_again(library_page, steam_libraries, app, tmp_path):
    steam_libraries += [tmp_path, Path("/Volumes/Games/steamapps/common")]
    library_page.on_enter()

    remove(library_page, tmp_path)
    assert listed(library_page) == [["/Volumes/Games/steamapps/common", "library_detected"]]
    library_page.on_enter()
    assert listed(library_page) == [["/Volumes/Games/steamapps/common", "library_detected"]]

    remove(library_page, "/Volumes/Games/steamapps/common")
    assert listed(library_page) == []
    assert app.footer.next_enabled is False

    type_path(library_page, tmp_path)
    find(library_page, ctk.CTkButton, "library_add_btn").invoke()
    library_page.on_leave()

    assert listed(library_page) == [[str(tmp_path), "library_detected"]]
    assert app.context.games_folders == [tmp_path]


@pytest.mark.parametrize("typed", ["{tmp}/SteamLibrary", "", "   "], ids=["missing", "empty", "blank"])
def test_library_refuses_to_add_a_folder_that_does_not_exist(library_page, tmp_path, typed):
    add = find(library_page, ctk.CTkButton, "library_add_btn")
    type_path(library_page, typed.format(tmp=tmp_path))
    add.invoke()
    assert "library_error_invalid" in texts(library_page)
    assert listed(library_page) == []

    type_path(library_page, tmp_path)
    add.invoke()

    assert "library_error_invalid" not in texts(library_page)


def test_library_adds_a_folder_left_in_the_field_before_going_on(library_page, app, monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    type_path(library_page, "  ~/SteamLibrary  ")
    assert library_page.can_go_next() is False
    assert "library_error_invalid" in texts(library_page)

    (tmp_path / "SteamLibrary").mkdir()

    assert library_page.can_go_next() is True
    library_page.on_leave()
    assert app.context.games_folders == [tmp_path / "SteamLibrary"]


@pytest.mark.parametrize(("typed", "chosen", "start", "result"), [
    ("{tmp}", "{tmp}/SteamLibrary", "{tmp}", "{tmp}/SteamLibrary"),
    ("{tmp}/missing", "{tmp}/SteamLibrary", "{home}", "{tmp}/SteamLibrary"),
    ("{tmp}", "", "{tmp}", "{tmp}"),
], ids=["from-typed-folder", "from-home", "cancelled"])
def test_library_browse_fills_in_the_chosen_folder(library_page, mocker, tmp_path, typed, chosen, start, result):
    fill = lambda text: text.format(tmp=tmp_path, home=Path.home())
    ask = mocker.patch("patcher.ui.pages.library_page.filedialog.askdirectory", return_value=fill(chosen))
    type_path(library_page, fill(typed))

    find(library_page, ctk.CTkButton, "...").invoke()

    assert ask.call_args.kwargs["initialdir"] == fill(start)
    assert path_entry(library_page).get() == fill(result)
