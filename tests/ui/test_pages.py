import hashlib
import threading
import time
import tkinter
from pathlib import Path
from types import SimpleNamespace

import customtkinter as ctk
import pytest

from patcher.core import (AppConfig, EngineType, Game, GuideConfig, GuideStepConfig, PatchContext, PatchMode,
                          PatchStatus, Planner, UpdateInfo)
from patcher.ui import BaseGuideWindow, PageRoute
from patcher.ui.base_page import BasePage
from patcher.ui.pages import (AllPatchedPage, DowngradePage, FailurePage, Hl2EditionPage, Hl2RequiredPage, LibraryPage,
                              LimitationsPage, NoGamesPage, OptionsPage, ProgressPage, SelectionPage, SuccessPage,
                              SummaryPage, UpdateAvailablePage, WelcomePage)
from patcher.ui.widgets import LOGO_PATH, CommandBox, ListRow

RELEASE_URL = "https://github.com/kacper-jar/HLPatcher/releases/tag/3.3.0"
PATCHED = PatchStatus.ALREADY_PATCHED
SOURCE = EngineType.SOURCE
GOLDSRC = EngineType.GOLDSRC


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def translate(key, **kwargs):
    return " ".join([key, *(f"{name}={value}" for name, value in kwargs.items())])


class FakeFooter:
    next_enabled = None

    def set_next_enabled(self, enabled):
        self.next_enabled = enabled


class FakeRouter:
    def __init__(self):
        self.shown = []

    def show_page(self, route):
        self.shown.append(route)


class ScriptedPatcher:
    def __init__(self, context, config, component_callback=None, step_callback=None, stage_callback=None):
        self.component_callback = component_callback
        self.step_callback = step_callback
        self.stage_callback = stage_callback
        self.release = threading.Event()
        self.error = None
        self.stopped = False
        self.games = None
        self.timeline = ["Half-Life 2, step 1 of 2"]
        self.executor = object()

    def count_components(self, games):
        return sum(comp.needs_patch for game in games for comp in game.components)

    def run(self, games):
        self.games = games
        for comp in [comp for game in games for comp in game.components if comp.needs_patch]:
            self.component_callback(comp)
            self.step_callback(1, 2, ["long", "heavy"])
        self.release.wait(5)
        if self.stopped:
            raise RuntimeError("Execution stopped by user")
        if self.error:
            raise self.error

    def stop(self):
        self.stopped = True
        self.release.set()


def widgets(parent, kind):
    found = []
    for child in parent.winfo_children():
        if isinstance(child, kind):
            found.append(child)
        found += widgets(child, kind)
    return found


def texts(parent):
    return [text for label in widgets(parent, ctk.CTkLabel) if (text := label.cget("text"))]


def find(parent, kind, text):
    return next(widget for widget in widgets(parent, kind) if widget.cget("text") == text)


def run_until(root, condition, timeout=5.0):
    deadline = time.monotonic() + timeout

    def check():
        try:
            done = condition() or time.monotonic() > deadline
        except Exception:
            root.quit()
            raise
        if done:
            root.quit()
        else:
            root.after(20, check)

    root.after(20, check)
    root.mainloop()
    return condition()


def eventually(condition, timeout=5.0):
    deadline = time.monotonic() + timeout
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.01)
    return condition()


@pytest.fixture
def guides():
    return {}


@pytest.fixture
def app(tmp_path, guides):
    return SimpleNamespace(i18n=SimpleNamespace(t=translate), app_config=AppConfig(),
                           context=PatchContext(working_dir=tmp_path / "work"), update_info=None,
                           footer=FakeFooter(), router=FakeRouter(),
                           guide_registry=SimpleNamespace(get_guide=guides.get))


@pytest.fixture(autouse=True)
def disk(mocker, tmp_path):
    disk = SimpleNamespace(free=28_100_000_000, available=31_000_000_000)
    mocker.patch("patcher.ui.pages.selection_page.DiskSpace", {tmp_path: disk}.__getitem__)
    mocker.patch("patcher.ui.pages.summary_page.DiskSpace", {tmp_path: disk}.__getitem__)
    return disk


@pytest.fixture
def make_page(tk_root, app):
    return lambda page_class: page_class(ctk.CTkFrame(tk_root), app)


AVAILABLE_SPACE = ["summary_available", "summary_available_est gb=28.1",
                   "summary_clearable", "summary_available_est gb=2.9"]

NAVIGATION = [
    (WelcomePage, False, True, PageRoute.LIBRARY, None),
    (UpdateAvailablePage, True, True, PageRoute.LIBRARY, PageRoute.WELCOME),
    (LibraryPage, True, True, PageRoute.SCAN_AND_ROUTE, PageRoute.WELCOME),
    (NoGamesPage, True, False, None, PageRoute.LIBRARY),
    (AllPatchedPage, True, False, None, PageRoute.LIBRARY),
    (Hl2EditionPage, True, True, PageRoute.SELECTION, PageRoute.LIBRARY),
    (SelectionPage, True, True, PageRoute.OPTIONS, PageRoute.LIBRARY),
    (Hl2RequiredPage, True, False, None, PageRoute.SELECTION),
    (OptionsPage, True, True, PageRoute.LIMITATIONS, PageRoute.SELECTION),
    (LimitationsPage, True, True, PageRoute.CHECK_DOWNGRADE, PageRoute.OPTIONS),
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


def path_entry(page):
    [entry] = widgets(page, ctk.CTkEntry)
    return entry


def type_path(page, path):
    path_entry(page).delete(0, "end")
    path_entry(page).insert(0, str(path))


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


def listed(page):
    return [texts(row) for row in widgets(page, ListRow) if row.winfo_manager()]


def remove(page, path):
    row = next(row for row in widgets(page, ListRow) if str(path) in texts(row))
    find(row, ctk.CTkButton, "library_remove_btn").invoke()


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


@pytest.fixture
def library_games(app, make_component, tmp_path):
    app.context.games = [
        Game("GoldSrc (Half-Life)", tmp_path / "Half-Life", GOLDSRC, [
            make_component("GoldSrc Engine", "", GOLDSRC, auto_select=True, estimated_patch_time=1,
                           estimated_free_space_required=350),
            make_component("Half-Life", "valve", GOLDSRC, depends_on=["goldsrc-engine"], estimated_patch_time=1,
                           estimated_free_space_required=60),
            make_component("Half-Life: Opposing Force", "gearbox", GOLDSRC, PATCHED, id="opposing-force"),
        ]),
        Game("Source (Half-Life 2)", tmp_path / "Half-Life 2", SOURCE, [
            make_component("Half-Life 2", "hl2", SOURCE, estimated_patch_time=3, estimated_free_space_required=25),
        ]),
        Game("Source (Portal)", tmp_path / "Portal", SOURCE, [make_component("Portal", "portal", SOURCE, PATCHED)]),
    ]
    return {comp.id: comp for game in app.context.games for comp in game.components}


@pytest.fixture
def selection_page(make_page, library_games):
    page = make_page(SelectionPage)
    page.on_enter()
    return page


def checkbox(page, text):
    return find(page, ctk.CTkCheckBox, text)


def test_selection_offers_every_component_that_needs_patching(selection_page):
    selection_page.on_enter()

    assert [(box.cget("text"), box.get(), box.cget("state")) for box in widgets(selection_page, ctk.CTkCheckBox)] == [
        ("GoldSrc (Half-Life)", 1, "normal"),
        ("  Half-Life", 1, "normal"),
        ("  Half-Life: Opposing Forceselection_already_patched", 0, "disabled"),
        ("Source (Half-Life 2)", 1, "normal"),
        ("  Half-Life 2", 1, "normal"),
        ("Source (Portal)", 0, "disabled"),
        ("  Portalselection_already_patched", 0, "disabled"),
    ]


def estimate_texts(app, *components):
    minutes, megabytes = Planner(app.context.games).estimate(list(components))
    return ["selection_hint", "summary_time", f"summary_time_est mins={minutes}",
            "summary_space", f"summary_space_est gb={megabytes / 1000:.1f}", *AVAILABLE_SPACE]


def test_selection_shows_the_estimate_of_the_checked_components(selection_page, app, library_games):
    half_life, half_life_2 = library_games["half-life"], library_games["half-life-2"]
    before = texts(selection_page)

    checkbox(selection_page, "Source (Half-Life 2)").toggle()

    assert before == estimate_texts(app, half_life, half_life_2)
    assert texts(selection_page) == estimate_texts(app, half_life)


def test_selection_mentions_what_macos_can_clear_only_when_there_is_something(selection_page, disk):
    disk.available = disk.free + 40_000_000

    selection_page.on_enter()

    assert texts(selection_page)[-2:] == ["summary_available", "summary_available_est gb=28.1"]


def test_selection_game_checkbox_follows_its_components(selection_page):
    game, half_life = checkbox(selection_page, "GoldSrc (Half-Life)"), checkbox(selection_page, "  Half-Life")
    opposing_force = checkbox(selection_page, "  Half-Life: Opposing Forceselection_already_patched")

    game.toggle()
    assert (game.get(), half_life.get(), opposing_force.get()) == (0, 0, 0)

    game.toggle()
    assert (game.get(), half_life.get(), opposing_force.get()) == (1, 1, 0)

    half_life.toggle()
    assert (game.get(), half_life.get(), opposing_force.get()) == (0, 0, 0)

    half_life.toggle()
    assert (game.get(), half_life.get(), opposing_force.get()) == (1, 1, 0)


def test_selection_keeps_its_choices_when_shown_again(selection_page, app, library_games):
    checkbox(selection_page, "  Half-Life 2").toggle()

    selection_page.on_enter()

    assert checkbox(selection_page, "  Half-Life").get() == 1
    assert checkbox(selection_page, "  Half-Life 2").get() == 0
    assert checkbox(selection_page, "Source (Half-Life 2)").get() == 0
    assert texts(selection_page) == estimate_texts(app, library_games["half-life"])


def test_selection_keeps_its_choices_when_the_listed_games_change(selection_page, app, make_component, tmp_path):
    games = app.context.games
    complete = Game("Source (Half-Life 2: Complete)", tmp_path / "Half-Life 2", SOURCE,
                    [make_component("Half-Life 2: Complete")])
    checkbox(selection_page, "  Half-Life 2").toggle()

    app.context.games = [complete]
    selection_page.on_enter()
    assert checkbox(selection_page, "  Half-Life 2: Complete").get() == 1

    app.context.games = games
    selection_page.on_enter()
    assert checkbox(selection_page, "  Half-Life 2").get() == 0


def test_selection_saves_the_checked_components_and_needs_at_least_one(selection_page, app, library_games):
    checkbox(selection_page, "Source (Half-Life 2)").toggle()
    selection_page.on_leave()
    assert app.context.selected_components == [library_games["half-life"]]
    assert (selection_page.can_go_next(), app.footer.next_enabled) == (True, True)

    checkbox(selection_page, "GoldSrc (Half-Life)").toggle()
    assert (selection_page.can_go_next(), app.footer.next_enabled) == (False, False)

    selection_page.on_enter()
    assert app.footer.next_enabled is False

    checkbox(selection_page, "  Half-Life").toggle()
    assert app.footer.next_enabled is True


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

    assert (app.context.patch_mode, app.context.create_backup, app.context.compress_backup) == expected
    assert find(page, ctk.CTkCheckBox, "options_backup_compress").cget("state") == compress_state


def test_debug_options_only_show_in_debug_mode(make_page):
    assert "options_debug_title" not in texts(make_page(OptionsPage))


def test_debug_options_start_checked_and_are_saved(make_page, app):
    app.app_config.debug = True
    app.context.keep_working_dir = True
    page = make_page(OptionsPage)
    page.on_leave()
    assert (app.context.keep_working_dir, app.context.suppress_warnings) == (True, True)

    find(page, ctk.CTkCheckBox, "options_debug_keep_folder").toggle()
    find(page, ctk.CTkCheckBox, "options_debug_suppress_warnings").toggle()
    page.on_leave()

    assert (app.context.keep_working_dir, app.context.suppress_warnings) == (False, False)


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
        setattr(app.context, name, value)
    page = make_page(SummaryPage)

    page.on_enter()
    page.on_enter()

    assert texts(page) == ["summary_games", "Half-Life", "Half-Life 2", "summary_time", "summary_time_est mins=12",
                           "summary_space", f"summary_space_est gb={space}", *AVAILABLE_SPACE,
                           "options_mode_title", *shown]


def test_summary_goes_back_to_the_downgrade_page_when_there_was_one(make_page, downgrade_files):
    assert make_page(SummaryPage).get_back_page_key() == PageRoute.DOWNGRADE


@pytest.fixture
def downgrade_files(app, make_component, tmp_path):
    half_life_2 = Game("Source (Half-Life 2)", tmp_path / "Half-Life 2", SOURCE, [
        make_component("Half-Life 2", "hl2", SOURCE, downgrade_group="hl2",
                       downgrade_requires={"hl2/bin/client.dylib": sha256(b"hl2 client")}),
        make_component("Half-Life 2: Lost Coast", "lostcoast", SOURCE, id="half-life-2-lost-coast",
                       downgrade_group="hl2",
                       downgrade_requires={"lostcoast/bin/client.dylib": sha256(b"lost coast client")}),
        make_component("Half-Life 2: Episodic", "episodic", SOURCE, id="half-life-2-episodic", downgrade_group="hl2",
                       downgrade_requires={"episodic/bin/client.dylib": sha256(b"episodic client")}),
    ])
    deathmatch = Game("Source (Half-Life 2 Deathmatch)", tmp_path / "Half-Life 2 Deathmatch", SOURCE, [
        make_component("Half-Life 2: Deathmatch", "hl2mp", SOURCE, id="half-life-2-deathmatch",
                       downgrade_requires={"hl2mp/bin/client.dylib": ""}),
    ])
    portal = Game("Source (Portal)", tmp_path / "Portal", SOURCE, [make_component("Portal", "portal", SOURCE)])
    app.context.games = [half_life_2, deathmatch, portal]
    app.context.selected_components = [*half_life_2.components[:2], *deathmatch.components, *portal.components]
    return {
        "hl2": (half_life_2.path / "hl2/bin/client.dylib", b"hl2 client"),
        "half-life-2-lost-coast": (half_life_2.path / "lostcoast/bin/client.dylib", b"lost coast client"),
        "deathmatch": (deathmatch.path / "hl2mp/bin/client.dylib", b"any client"),
    }


def downgrade(files, **contents):
    for name, (path, content) in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents.get(name, content))


@pytest.fixture
def open_downgrade_page(make_page, tk_root):
    def open_page():
        page = make_page(DowngradePage)
        status_bar = page.get_custom_footer_widget(ctk.CTkFrame(tk_root))
        page.on_enter()
        return page, status_bar

    return open_page


def status(status_bar):
    [label] = widgets(status_bar, ctk.CTkLabel)
    return label.cget("text")


def test_downgrade_shows_a_card_per_group_of_selected_components(open_downgrade_page, downgrade_files):
    page, _ = open_downgrade_page()
    page.on_enter()

    assert texts(page) == ["Half-Life 2downgrade_group_others count=1", "Half-Life 2: Deathmatch"]
    assert [button.cget("text") for button in widgets(page, ctk.CTkButton)] == ["downgrade_guide_btn"] * 2


def make_unreadable(files):
    downgrade(files)
    files["hl2"][0].chmod(0)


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


@pytest.fixture
def failure_report(mocker, tmp_path):
    report = mocker.patch("patcher.ui.pages.progress_page.FailureReport")
    report.return_value.write.return_value = tmp_path / "HLPatcher-failure-2026-10-06_14-03-11.zip"
    return report


@pytest.fixture
def progress_page(make_page, app, make_component, mocker, tmp_path, failure_report):
    mocker.patch("patcher.ui.pages.progress_page.Patcher", ScriptedPatcher)
    half_life_2 = Game("Source (Half-Life 2)", tmp_path / "Half-Life 2", SOURCE, [
        make_component("Half-Life 2", "hl2", SOURCE),
        make_component("Half-Life 2: Lost Coast", "lostcoast", SOURCE, id="half-life-2-lost-coast"),
        make_component("Half-Life 2: Episodic", "episodic", SOURCE, id="half-life-2-episodic"),
    ])
    app.context.games = [half_life_2]
    app.context.selected_components = half_life_2.components[:2]
    page = make_page(ProgressPage)
    page.on_enter()
    yield page
    page.stop_patching()
    eventually(lambda: not page.is_patching())


def test_progress_shows_the_component_and_step_being_patched(progress_page, tk_root, app):
    assert run_until(tk_root, lambda: "progress_patching_count current=2 total=2" in texts(progress_page))
    assert "Half-Life 2: Lost Coast" in texts(progress_page)
    overall, step = widgets(progress_page, ctk.CTkProgressBar)

    assert [comp.id for comp in progress_page.patcher.games[0].components] == ["half-life-2", "half-life-2-lost-coast"]
    assert (overall.get(), step.get()) == (0.5, 0.5)
    assert "progress_step_format current=1 total=2" in texts(progress_page)

    progress_page.patcher.release.set()

    assert run_until(tk_root, lambda: app.router.shown == [PageRoute.SUCCESS])
    assert (overall.get(), step.get()) == (1.0, 1.0)


def test_progress_shows_a_card_for_each_tag_of_the_current_step(progress_page, tk_root):
    def shown_cards():
        return [message for message in ("progress_long_step", "progress_heavy_step")
                if find(progress_page, ctk.CTkLabel, message).master.master.winfo_manager() == "pack"]

    assert run_until(tk_root, lambda: shown_cards() == ["progress_long_step", "progress_heavy_step"])

    progress_page.patcher.step_callback(2, 2, ["heavy"])
    assert run_until(tk_root, lambda: shown_cards() == ["progress_heavy_step"])

    progress_page.patcher.step_callback(1, 1, [])
    assert run_until(tk_root, lambda: shown_cards() == [])


@pytest.mark.parametrize(("stage", "shown"), [
    ("backup", "progress_backing_up"),
    ("prepare", "progress_preparing"),
], ids=["backup", "prepare"])
def test_progress_shows_which_stage_comes_before_patching(progress_page, tk_root, stage, shown):
    name = find(progress_page, ctk.CTkLabel, "")
    assert run_until(tk_root, lambda: name.master.winfo_manager() == "pack")

    progress_page.patcher.stage_callback(stage)

    assert run_until(tk_root, lambda: shown in texts(progress_page))
    assert name.master.winfo_manager() == ""


@pytest.mark.parametrize(("content", "shown"),
                         [(LOGO_PATH.read_bytes(), True), (b"not an image", False), (None, False)],
                         ids=["icon", "broken-icon", "no-icon"])
def test_progress_shows_the_steam_icon_when_there_is_one(progress_page, tk_root, make_component, mocker, tmp_path,
                                                         content, shown):
    icon = tmp_path / "icon.jpg"
    if content:
        icon.write_bytes(content)
    mocker.patch("patcher.ui.pages.progress_page.SteamIcons.find", return_value=icon if content else None)

    progress_page.patcher.component_callback(make_component("Half-Life: Opposing Force", steam_app_id=50))

    assert run_until(tk_root, lambda: "Half-Life: Opposing Force" in texts(progress_page))
    name = find(progress_page, ctk.CTkLabel, "Half-Life: Opposing Force")
    icon_label = next(child for child in name.master.winfo_children() if type(child) is tkinter.Label)
    assert (icon_label.winfo_manager() == "pack") is shown


def test_progress_reports_a_failure_with_a_saved_log_file(progress_page, tk_root, app, failure_report, tmp_path):
    error = RuntimeError("git clone failed")
    progress_page.patcher.error = error

    progress_page.patcher.release.set()

    assert run_until(tk_root, lambda: app.router.shown == [PageRoute.FAILURE])
    patcher = progress_page.patcher
    failure_report.assert_called_once_with(app.context, app.app_config, patcher.timeline, patcher.executor)
    failure_report.return_value.write.assert_called_once_with(error)
    assert app.context.patching_error == "git clone failed"
    assert app.context.failure_report == tmp_path / "HLPatcher-failure-2026-10-06_14-03-11.zip"
    assert "progress_collecting_logs" in texts(progress_page)


def test_progress_reports_the_real_error_even_when_the_window_was_busy(progress_page, tk_root, app):
    progress_page.patcher.error = RuntimeError("git clone failed")
    time.sleep(1.5)

    progress_page.patcher.release.set()

    assert run_until(tk_root, lambda: app.router.shown == [PageRoute.FAILURE])
    assert app.context.patching_error == "git clone failed"


def test_stopping_the_patch_is_not_reported_as_a_failure(progress_page, tk_root, app, failure_report):
    assert run_until(tk_root, lambda: "progress_step_format current=1 total=2" in texts(progress_page))

    progress_page.stop_patching()

    assert run_until(tk_root, lambda: not progress_page.is_patching())
    run_until(tk_root, lambda: False, timeout=0.2)

    assert app.router.shown == []
    assert app.context.patching_error == ""
    assert "progress_stopping" in texts(progress_page)
    failure_report.assert_not_called()


@pytest.mark.parametrize(("error", "shown"), [("git clone failed", "git clone failed"), ("", "failure_unknown")],
                         ids=["known-error", "unknown-error"])
def test_failure_page_shows_what_went_wrong(make_page, app, error, shown):
    app.context.patching_error = error
    page = make_page(FailurePage)

    page.on_enter()

    assert shown in texts(page)


def test_failure_page_offers_the_saved_log_file_in_finder(make_page, app, mocker, tmp_path):
    reveal = mocker.patch("patcher.ui.pages.failure_page.subprocess.run")
    app.context.failure_report = tmp_path / "HLPatcher-failure-2026-10-06_14-03-11.zip"
    page = make_page(FailurePage)

    page.on_enter()
    report_button = find(page, ctk.CTkButton, "failure_report_btn")
    report_button.invoke()

    shown = [widget.cget("text") for widget in report_button.master.pack_slaves() if isinstance(widget, ctk.CTkButton)]
    assert shown == ["failure_report_btn", "failure_issue_btn"]
    assert "failure_help_report" in texts(page)
    reveal.assert_called_once_with(["open", "-R", str(app.context.failure_report)])


def test_failure_page_asks_for_the_terminal_output_when_no_log_file_was_saved(make_page, app, tmp_path):
    app.context.failure_report = tmp_path / "HLPatcher-failure-2026-10-06_14-03-11.zip"
    page = make_page(FailurePage)
    page.on_enter()

    app.context.failure_report = None
    page.on_enter()

    assert "failure_help" in texts(page)
    assert "failure_help_report" not in texts(page)
    assert find(page, ctk.CTkButton, "failure_report_btn").winfo_manager() == ""


@pytest.mark.parametrize("page_class", [
    AllPatchedPage,
    FailurePage,
    Hl2RequiredPage,
    LibraryPage,
    LimitationsPage,
    NoGamesPage,
    OptionsPage,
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


def test_downgrade_page_labels_use_wraplength(open_downgrade_page, downgrade_files):
    page, status_bar = open_downgrade_page()
    labels = [label for label in widgets(page, ctk.CTkLabel) if label.cget("text")]
    labels += widgets(status_bar, ctk.CTkLabel)
    assert labels
    assert all(label.cget("wraplength") > 0 for label in labels)


def test_summary_page_labels_use_wraplength(make_page, app, library_games):
    app.context.selected_components = [library_games["half-life"]]
    page = make_page(SummaryPage)
    page.on_enter()
    labels = widgets(page, ctk.CTkLabel)
    assert labels
    assert all(label.cget("wraplength") > 0 for label in labels)


def test_guide_window_labels_use_wraplength(tk_root, app):
    window = BaseGuideWindow(tk_root, app, title="Guide Title")
    window.add_step("step_title", "step_desc")
    labels = [label for label in widgets(window.content_frame, ctk.CTkLabel) if label.cget("text")]
    assert labels
    assert all(label.cget("wraplength") > 0 for label in labels)
    window.destroy()
