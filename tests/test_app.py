import logging
import threading
import time
import tkinter
from types import SimpleNamespace

import customtkinter as ctk

import pytest

from patcher.app import App
from patcher.core import AppConfig, DiskSpace, EngineType, Game, UpdateInfo
from patcher.ui import PageRoute

RELEASE_URL = "https://github.com/kacper-jar/HLPatcher/releases/tag/3.3.0"
HASH = "5f70bf18a086007016e948b04aed3b82103a36bea41755b6cddfaf10ace3c6ef"

HALF_LIFE = ["Half-Life/hl_osx", "Half-Life/valve/liblist.gam"]
PATCHED_HALF_LIFE = HALF_LIFE + ["Half-Life/hl.sh", "Half-Life/libxash.dylib", "Half-Life/libmenu.dylib",
                                 "Half-Life/SDL2.framework/SDL2", "Half-Life/valve/dlls/hl_arm64.dylib",
                                 "Half-Life/valve/cl_dlls/client_arm64.dylib"]
HALF_LIFE_2 = ["Half-Life 2/hl2_osx", "Half-Life 2/hl2/gameinfo.txt"]
PATCHED_HALF_LIFE_2 = HALF_LIFE_2 + ["Half-Life 2/hl2.sh", "Half-Life 2/hl2/bin/libclient.dylib",
                                     "Half-Life 2/hl2/bin/libserver.dylib"]
HL2DM = ["Half-Life 2 Deathmatch/hl2mp/gameinfo.txt"]
HALF_LIFE_SOURCE = ["Half-Life 2/hl1/gameinfo.txt"]
HL2_COMPLETE = ["Half-Life 2/hl2_complete/gameinfo.txt"]
PATCHED_HL2_COMPLETE = HL2_COMPLETE + ["Half-Life 2/hl2.sh", "Half-Life 2/hl2_complete/bin/libclient.dylib",
                                       "Half-Life 2/hl2_complete/bin/libserver.dylib"]


class FakePatcher:
    hold = False

    def __init__(self, context, config, component_callback=None, step_callback=None, stage_callback=None):
        self.context = context
        self.started = threading.Event()
        self.stopped = threading.Event()
        self.working_dir_when_stopped = None

    def count_components(self, games):
        return 0

    def run(self, games):
        self.started.set()
        if self.hold:
            self.stopped.wait(5)
            time.sleep(0.2)
            self.working_dir_when_stopped = self.context.working_dir.exists()
            raise RuntimeError("Execution stopped by user")

    def stop(self):
        self.stopped.set()


def eventually(condition, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.01)
    return bool(condition())


def closed(app):
    try:
        app.winfo_exists()
    except tkinter.TclError:
        return True
    return False


def run_until(app, condition, timeout=5.0):
    deadline = time.monotonic() + timeout

    def check():
        if condition() or time.monotonic() > deadline:
            app.quit()
        else:
            app.after(10, check)

    if not closed(app):
        app.after(10, check)
        app.mainloop()
    return condition()


def install(library, *files):
    library.mkdir(parents=True, exist_ok=True)
    for file in files:
        (library / file).parent.mkdir(parents=True, exist_ok=True)
        (library / file).touch()


def label_texts(widget):
    for child in widget.winfo_children():
        if isinstance(child, ctk.CTkLabel):
            yield child.cget("text")
        yield from label_texts(child)


def open_library(app, library):
    app.router.show_page(PageRoute.LIBRARY)
    page = app.router.get_current_page()
    for path in page._libraries():
        page._remove(path)
    page._path_var.set(str(library))
    app.router.go_next()


def button_texts(footer):
    return [widget.cget("text") for widget in footer.winfo_children() if isinstance(widget, ctk.CTkButton)]


@pytest.fixture(autouse=True)
def fake_patcher(mocker):
    return mocker.patch("patcher.ui.pages.progress_page.Patcher", FakePatcher)


@pytest.fixture
def update_check(mocker):
    return mocker.patch("patcher.app.Updater.check_for_update", return_value=None)


@pytest.fixture
def make_app(update_check, mocker, tmp_path):
    mocker.patch.object(DiskSpace, "available", 10 ** 12)
    mocker.patch("patcher.ui.pages.library_page.SteamLibraries.find", return_value=[])
    apps = []

    def factory(debug=False):
        app = App(AppConfig(debug=debug))
        app.context.working_dir = tmp_path / "working_dir"
        apps.append(app)
        return app

    yield factory
    for app in apps:
        try:
            app.update()
            app.destroy()
        except tkinter.TclError:
            pass


@pytest.fixture
def app(make_app):
    return make_app()


@pytest.fixture
def library(tmp_path):
    return tmp_path / "SteamLibrary"


def test_starts_on_the_welcome_page_with_the_shipped_data(app, pytestconfig):
    assert app.router.current_page_key == PageRoute.WELCOME
    assert app.title() == "HLPatcher"
    assert app.context.script_dir == pytestconfig.rootpath.resolve()
    assert app.guide_registry.get_guide("hl2") is not None
    assert {"en-US", "pl-PL"} <= set(app.i18n.available_langs)


@pytest.mark.parametrize(("info", "shown"), [
    (UpdateInfo("3.3.0", True, RELEASE_URL), PageRoute.UPDATE_AVAILABLE),
    (UpdateInfo("3.2.1", False, RELEASE_URL), PageRoute.LIBRARY),
    (None, PageRoute.LIBRARY),
], ids=["update-available", "up-to-date", "check-failed"])
def test_waits_for_the_update_check_when_next_is_clicked_early(make_app, update_check, mocker, info, shown):
    mocker.patch("patcher.__version__", "3.2.1")
    release_check = threading.Event()

    def check(_version):
        release_check.wait(5)
        return info

    update_check.side_effect = check
    app = make_app()

    try:
        app.router.go_next()
        assert app.router.current_page_key == PageRoute.WELCOME
    finally:
        release_check.set()

    assert run_until(app, lambda: app.router.current_page_key == shown)
    assert update_check.call_args.args == ("3.2.1",)
    assert app.update_info == info


@pytest.mark.parametrize(("files", "shown"), [
    ([], PageRoute.NO_GAMES),
    (PATCHED_HALF_LIFE, PageRoute.ALL_PATCHED),
    (HALF_LIFE + PATCHED_HALF_LIFE_2, PageRoute.SELECTION),
    (HALF_LIFE_2 + HL2_COMPLETE, PageRoute.HL2_EDITION),
    (PATCHED_HALF_LIFE_2 + HL2_COMPLETE, PageRoute.HL2_EDITION),
    (HALF_LIFE_2 + PATCHED_HL2_COMPLETE + HALF_LIFE_SOURCE, PageRoute.SELECTION),
], ids=["no-games", "all-patched", "something-to-patch", "two-half-life-2-versions",
        "older-version-patched-before-an-update", "half-life-source-next-to-patched-complete"])
def test_scans_the_chosen_library_and_shows_what_it_found(app, library, files, shown):
    install(library, *files)

    open_library(app, library)

    assert app.router.current_page_key == shown
    assert app.context.games_folders == [library]


def test_scanning_another_library_rebuilds_the_selection(app, tmp_path):
    first, second = tmp_path / "First", tmp_path / "Second"
    install(first, *HALF_LIFE)
    install(second, *HALF_LIFE_2)
    open_library(app, first)
    first_selection = app.router.get_current_page()

    app.router.go_back()
    open_library(app, second)

    assert app.router.current_page_key == PageRoute.SELECTION
    assert app.router.get_current_page() is not first_selection
    assert not first_selection.winfo_exists()
    assert [game.name for game in app.context.games] == ["Source (Half-Life 2)"]


@pytest.mark.parametrize(("edition", "offered"), [
    (None, ["half-life-2-complete"]),
    ("half-life-2", ["half-life-2", "half-life-2-deathmatch"]),
], ids=["complete-preselected", "before-20th-anniversary"])
def test_the_half_life_2_version_decides_which_games_are_offered(app, library, edition, offered):
    install(library, *HALF_LIFE_2, *HL2_COMPLETE, *HL2DM)
    open_library(app, library)
    assert app.router.get_current_page()._classic_radio.cget("state") == "normal"
    if edition:
        app.router.get_current_page()._edition_var.set(edition)

    app.router.go_next()

    assert app.router.current_page_key == PageRoute.SELECTION
    assert [game.id for game in app.context.games] == offered

    app.router.go_back()

    assert app.router.current_page_key == PageRoute.HL2_EDITION


def test_keeps_half_life_2_complete_when_it_is_already_patched(app, library):
    install(library, *HALF_LIFE_2, *PATCHED_HL2_COMPLETE)
    open_library(app, library)

    assert app.router.current_page_key == PageRoute.ALL_PATCHED
    assert [game.id for game in app.context.games] == ["half-life-2-complete"]

    app.router.go_back()

    assert app.router.current_page_key == PageRoute.LIBRARY


def test_explains_the_games_a_patched_half_life_2_complete_hides(app, library):
    install(library, *HALF_LIFE_2, *PATCHED_HL2_COMPLETE, *HL2DM)
    open_library(app, library)
    page = app.router.get_current_page()

    assert app.router.current_page_key == PageRoute.HL2_EDITION
    assert page._classic_radio.cget("state") == "disabled"
    assert app.i18n.t("hl2_edition_complete_patched") in label_texts(page)

    app.router.go_next()

    assert app.router.current_page_key == PageRoute.ALL_PATCHED
    assert [game.id for game in app.context.games] == ["half-life-2-complete"]


def test_finds_half_life_2_in_another_steam_library(app, mocker, tmp_path):
    libraries = [tmp_path / "Internal", tmp_path / "External"]
    install(libraries[0], *HL2DM)
    install(libraries[1], *HALF_LIFE_2)
    mocker.patch("patcher.ui.pages.library_page.SteamLibraries.find", return_value=libraries)
    app.router.show_page(PageRoute.LIBRARY)

    app.router.go_next()
    app.router.go_next()

    assert app.router.current_page_key == PageRoute.OPTIONS
    assert {game.id: game.path.parent for game in app.context.games} == {
        "half-life-2": libraries[1], "half-life-2-deathmatch": libraries[0]}


@pytest.mark.parametrize(("files", "shown"), [
    (HL2DM, PageRoute.HL2_REQUIRED),
    (HALF_LIFE_2 + HL2DM, PageRoute.OPTIONS),
    (PATCHED_HALF_LIFE_2 + HL2DM, PageRoute.OPTIONS),
], ids=["half-life-2-missing", "half-life-2-selected-too", "half-life-2-patched"])
def test_asks_for_half_life_2_before_its_multiplayer_games(app, library, files, shown):
    install(library, *files)
    open_library(app, library)

    app.router.go_next()

    assert app.router.current_page_key == shown


@pytest.mark.parametrize(("requires", "shown"), [
    ({"hl2mp/bin/client.dylib": HASH}, PageRoute.DOWNGRADE),
    ({}, PageRoute.SUMMARY),
], ids=["needs-downgrade", "ready-to-patch"])
def test_checks_for_downgrades_before_the_summary(app, make_component, library, requires, shown):
    hl2dm = make_component("Half-Life 2: Deathmatch", "hl2mp", downgrade_requires=requires)
    app.context.games = [Game("Half-Life 2 Deathmatch", library / "Half-Life 2 Deathmatch", EngineType.SOURCE, [hl2dm])]
    app.context.selected_components = [hl2dm]
    app.router.show_page(PageRoute.LIMITATIONS)

    app.router.go_next()

    assert app.router.current_page_key == shown


def test_switching_language_retranslates_the_footer_and_rebuilds_the_page(app):
    welcome = app.router.get_current_page()

    app.i18n.set_language("pl-PL")

    assert app.router.get_current_page() is not welcome
    assert app.router.get_current_page().get_title().startswith("Witaj w HLPatcher")
    assert button_texts(app.footer) == ["Wyjdź", "Wstecz", "Dalej"]


@pytest.mark.parametrize("quit_app", [
    lambda app: app.tk.call(app.protocol("WM_DELETE_WINDOW")),
    lambda app: app.tk.call("::tk::mac::Quit"),
    lambda app: next(widget for widget in app.footer.winfo_children()
                     if isinstance(widget, ctk.CTkButton) and widget.cget("text") == app.i18n.t("btn_quit")).invoke(),
], ids=["window-close", "cmd-q", "quit-button"])
def test_quitting_removes_the_working_dir_and_closes(app, quit_app):
    (app.context.working_dir / "buildvenv").mkdir(parents=True)

    quit_app(app)

    assert run_until(app, lambda: closed(app))
    assert not app.context.working_dir.exists()


def test_a_second_quit_request_is_ignored(app):
    app.tk.call("::tk::mac::Quit")

    app.tk.call("::tk::mac::Quit")

    assert closed(app)


def test_quitting_in_debug_mode_keeps_the_working_dir(make_app):
    app = make_app(debug=True)
    (app.context.working_dir / "buildvenv").mkdir(parents=True)

    app.tk.call("::tk::mac::Quit")

    assert run_until(app, lambda: closed(app))
    assert app.context.working_dir.is_dir()


def test_quitting_in_debug_mode_removes_the_working_dir_when_the_option_is_off(make_app):
    app = make_app(debug=True)
    (app.context.working_dir / "buildvenv").mkdir(parents=True)
    app.context.keep_working_dir = False

    app.tk.call("::tk::mac::Quit")

    assert run_until(app, lambda: closed(app))
    assert not app.context.working_dir.exists()


@pytest.fixture
def patching_page(app, mocker):
    mocker.patch.object(FakePatcher, "hold", True)
    (app.context.working_dir / "buildvenv").mkdir(parents=True)
    app.router.show_page(PageRoute.PROGRESS)
    page = app.router.get_current_page()
    assert eventually(page.patcher.started.is_set)
    return page


def press(app, dialog, key):
    def buttons(widget):
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkButton):
                yield child
            yield from buttons(child)

    next(button for button in buttons(dialog) if button.cget("text") == app.i18n.t(key)).invoke()


def test_quitting_while_patching_asks_first_and_can_be_called_off(app, patching_page):
    app.tk.call("::tk::mac::Quit")
    dialog = app._quit_dialog
    app.tk.call("::tk::mac::Quit")
    assert app._quit_dialog is dialog
    assert not patching_page.patcher.stopped.is_set()

    press(app, dialog, "quit_confirm_keep")

    assert not dialog.winfo_exists()
    assert patching_page.is_patching()
    assert not patching_page.patcher.stopped.is_set()

    app.tk.call("::tk::mac::Quit")
    assert app._quit_dialog.winfo_exists()
    patching_page.stop_patching()


def test_quitting_while_patching_waits_for_the_patcher_to_stop(app, patching_page):
    page = patching_page
    app.tk.call("::tk::mac::Quit")

    press(app, app._quit_dialog, "btn_quit")

    assert run_until(app, lambda: closed(app))
    assert page.patcher.stopped.is_set()
    assert page.patcher.working_dir_when_stopped is True
    assert not page.is_patching()
    assert not app.context.working_dir.exists()


def test_an_error_in_the_interface_goes_to_the_log(app, caplog):
    def broken_button():
        raise ValueError("the page lost its game list")

    app.after(0, broken_button)
    with caplog.at_level(logging.ERROR):
        run_until(app, lambda: caplog.records)

    record, = caplog.records
    assert record.getMessage() == "Unhandled error in the interface"
    assert record.exc_info[1].args == ("the page lost its game list",)


@pytest.fixture
def summary_page(app, library, mocker, tmp_path):
    mocker.patch("pathlib.Path.home", return_value=tmp_path)
    mocker.patch("shutil.disk_usage", return_value=SimpleNamespace(free=2_600_000_000))
    mocker.patch.object(DiskSpace, "available", 2_700_000_000)
    install(library, *HL2_COMPLETE)
    with open(library / "Half-Life 2" / "hl2_complete" / "hl2_complete_pak.vpk", "wb") as f:
        f.truncate(1_000_000_000)
    open_library(app, library)
    for _ in range(3):
        app.router.go_next()
    assert app.router.current_page_key == PageRoute.SUMMARY
    return app.router.get_current_page()


def open_dialogs(app):
    return [widget for widget in app.winfo_children() if isinstance(widget, ctk.CTkToplevel)]


def test_patching_is_blocked_until_it_fits_on_the_disk_with_the_backup(app, summary_page, mocker):
    assert app.i18n.t("summary_space_est", gb="3.5") in label_texts(summary_page)

    app.router.go_next()

    [dialog] = open_dialogs(app)
    assert app.i18n.t("low_space_desc", needed="3.5", free="2.7") in label_texts(dialog)

    press(app, dialog, "btn_close")
    assert open_dialogs(app) == []
    assert app.router.current_page_key == PageRoute.SUMMARY

    mocker.patch("shutil.disk_usage", return_value=SimpleNamespace(free=3_500_000_000))
    app.router.go_next()
    assert open_dialogs(app) == []
    assert app.router.current_page_key == PageRoute.PROGRESS
    assert run_until(app, lambda: app.router.current_page_key == PageRoute.SUCCESS)


@pytest.mark.parametrize(("key", "shown"), [
    ("btn_back", PageRoute.SUMMARY),
    ("btn_proceed", PageRoute.PROGRESS),
], ids=["back", "proceed"])
def test_asks_whether_to_go_on_when_only_macos_could_make_enough_room(app, summary_page, mocker, key, shown):
    mocker.patch.object(DiskSpace, "available", 4_100_000_000)

    app.router.go_next()

    [dialog] = open_dialogs(app)
    assert app.router.current_page_key == PageRoute.SUMMARY
    assert app.i18n.t("tight_space_desc", needed="3.5", free="2.6", extra="1.5") in label_texts(dialog)

    press(app, dialog, key)
    assert open_dialogs(app) == []
    assert app.router.current_page_key == shown


def test_patching_goes_on_when_it_fits_without_the_backup(app, summary_page):
    for _ in range(2):
        app.router.go_back()
    app.router.get_current_page()._backup_var.set(False)

    for _ in range(3):
        app.router.go_next()

    assert open_dialogs(app) == []
    assert app.router.current_page_key == PageRoute.PROGRESS
