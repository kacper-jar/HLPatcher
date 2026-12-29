from dataclasses import replace

import pytest

from patcher.core import EngineType, GitFetchStepConfig, Game, PatchStatus, Planner, Requirements

ENGINE = Requirements(patched={"goldsrc-engine": ["source-engine"]})
HL2_CLIENT = {"hl2/bin/client.dylib": "0" * 64}
OLDER_HALF_LIFE_2 = Requirements(downgraded={"half-life-2": HL2_CLIENT})


def summary(games):
    return [(game.name, [comp.id for comp in game.components]) for game in games]


@pytest.fixture
def games(tmp_path, make_component):
    def comp(name, subfolder, engine_type, minutes, space_mb, **fields):
        return make_component(name, subfolder, engine_type, estimated_time=minutes,
                              estimated_space=space_mb, **fields)

    goldsrc, source = EngineType.GOLDSRC, EngineType.SOURCE
    return [
        Game("Half-Life", tmp_path / "Half-Life", goldsrc, [
            comp("GoldSrc Engine", "", goldsrc, 1, 350, auto_select=True),
            comp("Half-Life", "valve", goldsrc, 1, 60, requires=ENGINE),
            comp("Opposing Force", "gearbox", goldsrc, 1, 60, requires=ENGINE),
        ]),
        Game("Half-Life 2", tmp_path / "Half-Life 2", source, [
            comp("Half-Life 2", "hl2", source, 3, 25),
            comp("Lost Coast", "lostcoast", source, 3, 25, id="half-life-2-lost-coast"),
        ]),
        Game("Half-Life 2 Deathmatch", tmp_path / "Half-Life 2 Deathmatch", source, [
            comp("Half-Life 2: Deathmatch", "hl2mp", source, 3, 25, id="half-life-2-deathmatch",
                 requires=OLDER_HALF_LIFE_2),
        ]),
        Game("Day of Defeat Source", tmp_path / "Day of Defeat Source", source, [
            comp("Day of Defeat: Source", "dod", source, 3, 25, id="day-of-defeat-source", requires=OLDER_HALF_LIFE_2),
        ]),
    ]


@pytest.fixture
def components(games):
    return {comp.id: comp for game in games for comp in game.components}


@pytest.fixture
def select(components):
    return lambda *ids: [components[comp_id] for comp_id in ids]


@pytest.fixture
def planner(games, components):
    def make(patched=()):
        for comp_id in patched:
            components[comp_id].status = PatchStatus.ALREADY_PATCHED
        return Planner(games)

    return make


@pytest.fixture
def editions(tmp_path, make_component):
    source = EngineType.SOURCE
    return [
        Game("Source (Half-Life 2)", tmp_path / "Half-Life 2", source, [
            make_component("Half-Life 2", "hl2"),
            make_component("Half-Life: Source", "hl1", id="half-life-source"),
        ], id="half-life-2"),
        Game("Source (Half-Life 2)", tmp_path / "Half-Life 2", source, [
            make_component("Half-Life 2: Complete", "hl2_complete", id="half-life-2-complete"),
        ], id="half-life-2-complete"),
        Game("Source (Portal)", tmp_path / "Portal", source, [make_component("Portal", "portal")], id="portal"),
        Game("Source (Half-Life 2 Deathmatch)", tmp_path / "Half-Life 2 Deathmatch", source, [
            make_component("Half-Life 2: Deathmatch", "hl2mp", id="half-life-2-deathmatch", requires=OLDER_HALF_LIFE_2),
        ], id="half-life-2-deathmatch"),
    ]


def test_plans_the_selected_components_by_game_in_detection_order(planner, select):
    plan = planner().plan(select("half-life-2-deathmatch", "half-life-2-lost-coast", "half-life-2"))

    assert summary(plan) == [
        ("Half-Life 2", ["half-life-2", "half-life-2-lost-coast"]),
        ("Half-Life 2 Deathmatch", ["half-life-2-deathmatch"]),
    ]


def test_adds_the_auto_selected_engine_and_patches_it_first(games, planner, select):
    half_life = games[0]
    half_life.components.append(half_life.components.pop(0))

    plan = planner().plan(select("opposing-force", "half-life"))

    assert summary(plan) == [("Half-Life", ["goldsrc-engine", "half-life", "opposing-force"])]


def test_leaves_out_an_auto_selected_engine_that_is_already_patched(planner, select):
    plan = planner(patched=["goldsrc-engine"]).plan(select("half-life"))

    assert summary(plan) == [("Half-Life", ["half-life"])]


def test_does_not_patch_a_game_that_only_has_to_be_downgraded(planner, select):
    plan = planner().plan(select("half-life-2-deathmatch"))

    assert summary(plan) == [("Half-Life 2 Deathmatch", ["half-life-2-deathmatch"])]


def test_plans_copies_of_the_games_and_leaves_the_originals_untouched(games, planner, select):
    half_life = games[0]

    [planned] = planner().plan(select("half-life"))

    assert (planned.name, planned.path, planned.engine_type) == (half_life.name, half_life.path, half_life.engine_type)
    assert [comp.id for comp in half_life.components] == ["goldsrc-engine", "half-life", "opposing-force"]


@pytest.mark.parametrize(("selected", "patched", "expected"), [
    ([], [], (0, 0)),
    (["half-life", "opposing-force"], [], (1 + 1 + 1, 350 + 60 + 60 + 150)),
    (["half-life"], ["goldsrc-engine"], (1, 60 + 150)),
    (["half-life-2", "half-life-2-lost-coast"], [], (3 + 3 + 7, 25 + 25 + 1500 + 150)),
    (["half-life", "half-life-2-deathmatch"], [], (1 + 1 + 3 + 7, 350 + 60 + 25 + 1500 + 150)),
], ids=["nothing", "mods-with-engine", "engine-already-patched", "source-games", "both-engines"])
def test_estimates_minutes_and_megabytes(planner, select, selected, patched, expected):
    assert planner(patched).estimate(select(*selected)) == expected


@pytest.mark.parametrize(("engines", "expected"), [
    (["source-engine", "source-engine"], (3 + 3 + 7, 25 + 25 + 1500 + 150)),
    (["source-engine", "source-engine-anniversary"], (3 + 3 + 7 + 7, 25 + 25 + 1500 + 2100 + 150)),
], ids=["same-engine", "two-engines"])
def test_counts_the_source_engine_build_once_per_engine(tmp_path, make_component, engines, expected):
    components = [make_component(f"Game {index}", f"game{index}", estimated_time=3,
                                 estimated_space=25,
                                 steps=[GitFetchStepConfig("git-fetcher", patch_dir_name=engine)])
                  for index, engine in enumerate(engines)]
    games = [Game("Source", tmp_path / "Source", EngineType.SOURCE, components)]

    assert Planner(games).estimate(components) == expected


@pytest.mark.parametrize(("requires", "selected", "patched", "unmet"), [
    (Requirements(installed=["half-life-2", "portal"]), [], [], ["portal"]),
    (Requirements(downgraded={"half-life-2": {}, "portal": {}}), [], [], ["portal"]),
    (Requirements(patched={"half-life-2": ["source-engine"]}), [], [], ["half-life-2"]),
    (Requirements(patched={"half-life-2": ["source-engine"]}), ["half-life-2"], [], []),
    (Requirements(patched={"half-life-2": ["source-engine"]}), [], ["half-life-2"], []),
    (Requirements(patched={"half-life-2": ["anniversary"]}), ["half-life-2"], [], ["half-life-2"]),
    (Requirements(patched={"goldsrc-engine": ["source-engine"]}), [], [], []),
], ids=["not-installed", "nothing-to-downgrade", "not-selected", "selected-too", "already-patched", "another-patch",
        "auto-selected"])
def test_finds_the_games_a_patch_still_needs(planner, components, select, requires, selected, patched, unmet):
    patch = replace(components["half-life-2-deathmatch"].patch, requires=requires)

    assert planner(patched).unmet_requirements(patch, select(*selected)) == unmet


def test_offers_only_the_patches_that_need_nothing_more(planner, select):
    [deathmatch] = select("half-life-2-deathmatch")
    deathmatch.patches.append(replace(deathmatch.patch, id="anniversary", requires=Requirements(installed=["portal"])))

    assert [patch.id for patch in planner().usable_patches(deathmatch, [deathmatch])] == ["source-engine"]


def test_skips_the_selected_games_that_have_no_usable_patch(games, select):
    planner = Planner([game for game in games if game.name != "Half-Life 2"])
    selected = select("half-life", "half-life-2-deathmatch")

    assert planner.patchable(selected) == select("half-life")
    assert summary(planner.plan(selected)) == [("Half-Life", ["goldsrc-engine", "half-life"])]
    assert planner.estimate(selected) == planner.estimate(select("half-life"))
    assert planner.find_downgrades(selected) == []


def test_finds_each_game_to_downgrade_once_even_when_it_is_not_selected(planner, select):
    deathmatch, dod, lost_coast = select("half-life-2-deathmatch", "day-of-defeat-source", "half-life-2-lost-coast")
    dod_client, coast_client = {"dod/bin/client.dylib": "1" * 64}, {"lostcoast/bin/client.dylib": "2" * 64}
    dod.patch.requires = Requirements(downgraded={"day-of-defeat-source": dod_client, "half-life-2": HL2_CLIENT})
    lost_coast.patch.requires = Requirements(downgraded={"half-life-2-lost-coast": coast_client})
    lost_coast.patch.downgrade_group = "hl2"

    found = planner().find_downgrades([dod, deathmatch, lost_coast, *select("half-life")])

    assert [(item.game.name, item.component.id, item.guide, item.files) for item in found] == [
        ("Half-Life 2", "half-life-2", "hl2", HL2_CLIENT),
        ("Half-Life 2", "half-life-2-lost-coast", "hl2", coast_client),
        ("Day of Defeat Source", "day-of-defeat-source", "dod", dod_client),
    ]


def test_finds_the_games_that_share_a_folder(editions):
    assert [game.id for game in Planner(editions).find_editions()] == ["half-life-2", "half-life-2-complete"]
    assert Planner(editions[2:]).find_editions() == []


@pytest.mark.parametrize(("dropped", "kept"), [
    ("half-life-2", {"half-life-2-complete": ["half-life-2-complete"], "portal": ["portal"]}),
    ("half-life-2-complete", {"half-life-2": ["half-life-2", "half-life-source"], "portal": ["portal"],
                              "half-life-2-deathmatch": ["half-life-2-deathmatch"]}),
], ids=["complete-chosen", "classic-chosen"])
def test_dropping_a_game_also_drops_the_components_that_need_it(editions, dropped, kept):
    games = Planner(editions).without_game(dropped)

    assert {game.id: [comp.id for comp in game.components] for game in games} == kept


def test_dropping_a_game_keeps_the_components_that_have_another_patch(editions):
    [deathmatch] = editions[-1].components
    deathmatch.patches.append(replace(deathmatch.patch, id="anniversary", requires=Requirements()))

    games = Planner(editions).without_game("half-life-2")

    assert [game.id for game in games] == ["half-life-2-complete", "portal", "half-life-2-deathmatch"]
