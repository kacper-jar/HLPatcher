from types import SimpleNamespace

import customtkinter as ctk
import pytest

from patcher.core import AppConfig, EngineType, Game, PatchContext, PatchSettings, PatchStatus, Requirements
from tests.helpers import sha256

PATCHED = PatchStatus.ALREADY_PATCHED
SOURCE = EngineType.SOURCE
GOLDSRC = EngineType.GOLDSRC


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


def downgraded(**files):
    return Requirements(downgraded={name.replace("_", "-"): required for name, required in files.items()})


@pytest.fixture
def guides():
    return {}


@pytest.fixture
def app(tmp_path, guides):
    return SimpleNamespace(i18n=SimpleNamespace(t=translate), app_config=AppConfig(),
                           context=PatchContext(), settings=PatchSettings(tmp_path / "work", tmp_path),
                           update_info=None, footer=FakeFooter(), router=FakeRouter(),
                           guide_registry=SimpleNamespace(get_guide=guides.get))


@pytest.fixture(autouse=True)
def disk(mocker, tmp_path):
    disk = SimpleNamespace(free=28_100_000_000, available=31_000_000_000)
    for page in ("selection_page", "patches_page", "summary_page"):
        mocker.patch(f"patcher.ui.pages.{page}.DiskSpace", {tmp_path: disk}.__getitem__)
    return disk


@pytest.fixture
def make_page(tk_root, app):
    return lambda page_class: page_class(ctk.CTkFrame(tk_root), app)


@pytest.fixture
def library_games(app, make_component, tmp_path):
    app.context.games = [
        Game("GoldSrc (Half-Life)", tmp_path / "Half-Life", GOLDSRC, [
            make_component("GoldSrc Engine", "", GOLDSRC, auto_select=True, estimated_time=1,
                           estimated_space=350),
            make_component("Half-Life", "valve", GOLDSRC, estimated_time=1, estimated_space=60,
                           requires=Requirements(patched={"goldsrc-engine": ["source-engine"]})),
            make_component("Half-Life: Opposing Force", "gearbox", GOLDSRC, PATCHED, id="opposing-force"),
        ]),
        Game("Source (Half-Life 2)", tmp_path / "Half-Life 2", SOURCE, [
            make_component("Half-Life 2", "hl2", SOURCE, estimated_time=3, estimated_space=25),
        ]),
        Game("Source (Portal)", tmp_path / "Portal", SOURCE, [make_component("Portal", "portal", SOURCE, PATCHED)]),
    ]
    return {comp.id: comp for game in app.context.games for comp in game.components}


@pytest.fixture
def downgrade_files(app, make_component, tmp_path):
    hl2_client = {"hl2/bin/client.dylib": sha256(b"hl2 client")}
    half_life_2 = Game("Source (Half-Life 2)", tmp_path / "Half-Life 2", SOURCE, [
        make_component("Half-Life 2", "hl2", SOURCE, requires=downgraded(half_life_2=hl2_client)),
        make_component("Half-Life 2: Lost Coast", "lostcoast", SOURCE, id="half-life-2-lost-coast",
                       downgrade_group="hl2",
                       requires=downgraded(half_life_2_lost_coast={
                           "lostcoast/bin/client.dylib": sha256(b"lost coast client")})),
        make_component("Half-Life 2: Episodic", "episodic", SOURCE, id="half-life-2-episodic", downgrade_group="hl2",
                       requires=downgraded(half_life_2_episodic={
                           "episodic/bin/client.dylib": sha256(b"episodic client")})),
    ])
    deathmatch = Game("Source (Half-Life 2 Deathmatch)", tmp_path / "Half-Life 2 Deathmatch", SOURCE, [
        make_component("Half-Life 2: Deathmatch", "hl2mp", SOURCE, id="half-life-2-deathmatch",
                       requires=downgraded(half_life_2_deathmatch={"hl2mp/bin/client.dylib": ""},
                                           half_life_2=hl2_client)),
    ])
    portal = Game("Source (Portal)", tmp_path / "Portal", SOURCE, [make_component("Portal", "portal", SOURCE)])
    app.context.games = [half_life_2, deathmatch, portal]
    app.context.selected_components = [*half_life_2.components[:2], *deathmatch.components, *portal.components]
    return {
        "hl2": (half_life_2.path / "hl2/bin/client.dylib", b"hl2 client"),
        "half-life-2-lost-coast": (half_life_2.path / "lostcoast/bin/client.dylib", b"lost coast client"),
        "deathmatch": (deathmatch.path / "hl2mp/bin/client.dylib", b"any client"),
    }
