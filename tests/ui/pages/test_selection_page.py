import customtkinter as ctk
import pytest

from patcher.core import EngineType, Game, Planner
from patcher.ui.pages import SelectionPage
from tests.helpers import AVAILABLE_SPACE, find, texts, widgets

SOURCE = EngineType.SOURCE


def checkbox(page, text):
    return find(page, ctk.CTkCheckBox, text)


def estimate_texts(app, *components):
    minutes, megabytes = Planner(app.context.games).estimate(list(components))
    return ["selection_hint", "summary_time", f"summary_time_est mins={minutes}",
            "summary_space", f"summary_space_est gb={megabytes / 1000:.1f}", *AVAILABLE_SPACE]


@pytest.fixture
def selection_page(make_page, library_games):
    page = make_page(SelectionPage)
    page.on_enter()
    return page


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
