import threading
import time
import tkinter

import customtkinter as ctk
import pytest

from patcher.core import EngineType, Game
from patcher.ui import PageRoute
from patcher.ui.pages import ProgressPage
from patcher.ui.widgets import LOGO_PATH
from tests.helpers import eventually, find, run_until, texts, widgets

SOURCE = EngineType.SOURCE


class ScriptedPatcher:
    def __init__(self, settings, config, detected_games, component_callback=None, step_callback=None,
                 stage_callback=None):
        self.detected_games = detected_games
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
    app.context.detected_games = [half_life_2, Game("Source (Portal)", tmp_path / "Portal", SOURCE)]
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
    assert progress_page.patcher.detected_games == app.context.detected_games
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
    failure_report.assert_called_once_with(app.context, app.settings, app.app_config, patcher.timeline,
                                           patcher.executor)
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
