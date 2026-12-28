from dataclasses import replace

import customtkinter as ctk
import pytest

from patcher.ui.pages import PatchesPage
from tests.helpers import AVAILABLE_SPACE, texts, widgets

CLASSIC = "nillerusr/source-engine"
ANNIVERSARY = "Yash-Singh1/source-engine-anniversary"


def dropdowns(page):
    return [(menu.cget("values"), menu.get(), menu.cget("state")) for menu in widgets(page, ctk.CTkOptionMenu)]


def pick(page, row, name):
    widgets(page, ctk.CTkOptionMenu)[row]._dropdown_callback(name)


@pytest.fixture
def half_life_2(library_games):
    component = library_games["half-life-2"]
    component.patches.append(replace(component.patch, id="source-engine-anniversary", name=ANNIVERSARY,
                                     estimated_time=5, estimated_space=1025))
    return component


@pytest.fixture
def patches_page(make_page, app, library_games, half_life_2):
    app.context.selected_components = [library_games["half-life"], half_life_2]
    page = make_page(PatchesPage)
    page.on_enter()
    return page


def test_patches_shows_each_selected_game_with_its_patches(patches_page):
    patches_page.on_enter()

    assert texts(patches_page) == ["patches_hint", "Half-Life", "Half-Life 2", "summary_time",
                                   "summary_time_est mins=12", "summary_space", "summary_space_est gb=2.1",
                                   *AVAILABLE_SPACE]
    assert dropdowns(patches_page) == [([CLASSIC], CLASSIC, "disabled"), ([CLASSIC, ANNIVERSARY], CLASSIC, "normal")]


def test_picking_a_patch_uses_it_and_updates_the_estimates(patches_page, half_life_2):
    pick(patches_page, 1, ANNIVERSARY)

    assert half_life_2.patch.name == ANNIVERSARY
    shown = texts(patches_page)
    assert ("summary_time_est mins=14" in shown, "summary_space_est gb=3.1" in shown) == (True, True)


def test_patches_leaves_out_the_ones_that_cannot_work_and_goes_back_to_the_default(patches_page, app, half_life_2):
    default = half_life_2.patches[0]
    default.depends_on = ["opposing-force-2"]
    patches_page.on_enter()
    assert dropdowns(patches_page)[1] == ([ANNIVERSARY], ANNIVERSARY, "disabled")
    assert half_life_2.patch.name == ANNIVERSARY

    default.depends_on = []
    patches_page.on_enter()
    assert dropdowns(patches_page)[1] == ([CLASSIC, ANNIVERSARY], CLASSIC, "normal")
    assert half_life_2.patch.name == CLASSIC


def test_patches_keeps_a_picked_patch_when_shown_again(patches_page, half_life_2):
    pick(patches_page, 1, ANNIVERSARY)

    patches_page.on_enter()

    assert dropdowns(patches_page)[1] == ([CLASSIC, ANNIVERSARY], ANNIVERSARY, "normal")
    assert half_life_2.patch.name == ANNIVERSARY
