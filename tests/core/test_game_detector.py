import json
from dataclasses import replace

import pytest

from patcher.core import EngineType, GameDetector, Patch, PatchStatus, Requirements
from patcher.core.config_loader import load_components_config, load_games_config
from patcher.core.pipeline import parse_step_config

PATCHED = PatchStatus.ALREADY_PATCHED
UNPATCHED = PatchStatus.NEEDS_PATCH
PATCHED_ENGINE = ["libxash.dylib", "libmenu.dylib", "SDL2.framework/SDL2"]
LAUNCHERS = {"Half-Life": "hl.sh", "Half-Life 2": "hl2.sh"}
VALVES_SCRIPT = b"#!/bin/bash\n"
STEAM_LAUNCHER = b"\xcf\xfa\xed\xfe"


def touch(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch()


def components_by_id(games):
    return {comp.id: comp for game in games for comp in game.components}


@pytest.fixture
def definitions():
    return load_components_config()


@pytest.fixture
def game_configs(pytestconfig):
    return {game["id"]: game for game in json.loads((pytestconfig.rootpath / "data" / "games.json").read_text())}


@pytest.fixture
def full_library(tmp_path, definitions, game_configs):
    for game in game_configs.values():
        touch(tmp_path / game["folder"] / game["install_marker"])
        for comp_id in game["components"]:
            (tmp_path / game["folder"] / definitions[comp_id]["subfolder"]).mkdir(exist_ok=True)
    return tmp_path


def test_finds_every_supported_game_in_games_json_order(full_library, game_configs):
    games = GameDetector([full_library]).scan()

    assert [game.name for game in games] == [
        "GoldSrc (Half-Life)", "Source (Half-Life 2)", "Source (Half-Life 2)", "Source (Portal)",
        "Source (Half-Life 2 Deathmatch)", "Source (Day of Defeat Source)", "Source (Counter-Strike Source)",
    ]
    assert [(game.id, game.path, game.engine_type) for game in games] == [
        (game_id, full_library / config["folder"], EngineType(config["engine_type"]))
        for game_id, config in game_configs.items()
    ]


def test_finds_games_in_several_libraries(tmp_path):
    internal, external = tmp_path / "Internal" / "common", tmp_path / "External" / "common"
    touch(internal / "Half-Life 2 Deathmatch" / "hl2mp" / "gameinfo.txt")
    for file in ["hl2_osx", "hl2/gameinfo.txt"]:
        touch(external / "Half-Life 2" / file)

    games = GameDetector([internal, external]).scan()

    assert [(game.id, game.path) for game in games] == [
        ("half-life-2", external / "Half-Life 2"),
        ("half-life-2-deathmatch", internal / "Half-Life 2 Deathmatch"),
    ]


@pytest.mark.parametrize(("manifest", "used"), [
    ("External/steamapps/appmanifest_220.acf", "External"),
    ("Internal/steamapps/appmanifest_220.acf", "Internal"),
    ("External/steamapps/appmanifest_400.acf", "Internal"),
], ids=["second-library", "first-library", "neither"])
def test_uses_the_copy_steam_starts_when_two_libraries_have_the_game(tmp_path, manifest, used):
    folders = [tmp_path / library / "steamapps" / "common" for library in ["Internal", "External"]]
    for folder in folders:
        for file in ["hl2_osx", "hl2/gameinfo.txt"]:
            touch(folder / "Half-Life 2" / file)
    touch(folders[0] / "Half-Life 2" / "hl2_complete" / "gameinfo.txt")
    touch(tmp_path / manifest)

    games = GameDetector(folders).scan()

    assert {game.path for game in games} == {tmp_path / used / "steamapps" / "common" / "Half-Life 2"}


def test_lists_only_the_components_whose_folders_exist(mock_steam_library):
    for folder in ["valve", "gearbox", "cstrike"]:
        (mock_steam_library / "Half-Life" / folder).mkdir()
    for folder in ["hl2", "episodic"]:
        (mock_steam_library / "Half-Life 2" / folder).mkdir()

    games = GameDetector([mock_steam_library]).scan()

    assert {game.name: [comp.id for comp in game.components] for game in games} == {
        "GoldSrc (Half-Life)": ["goldsrc-engine", "half-life", "half-life-opposing-force", "counter-strike"],
        "Source (Half-Life 2)": ["half-life-2", "half-life-2-episodic"],
        "Source (Half-Life 2 Deathmatch)": ["half-life-2-deathmatch"],
        "Source (Day of Defeat Source)": ["day-of-defeat-source"],
        "Source (Counter-Strike Source)": ["counter-strike-source"],
    }


def test_every_component_carries_its_definition(full_library, definitions, game_configs):
    detected = components_by_id(GameDetector([full_library]).scan())
    game_of = {comp_id: game for game in game_configs.values() for comp_id in game["components"]}

    assert detected.keys() == definitions.keys()
    for definition in definitions.values():
        comp = detected[definition["id"]]
        assert (comp.name, comp.subfolder) == (definition["name"], definition["subfolder"])
        assert comp.auto_select == definition.get("auto_select", False)
        assert comp.steam_app_id == definition.get("steam_app_id", 0)
        assert comp.engine_type == EngineType(game_of[definition["id"]]["engine_type"])
        assert comp.patches == [Patch(**{**patch, "requires": Requirements(**patch.get("requires", {})),
                                         "steps": [parse_step_config(step) for step in patch["steps"]]})
                                for patch in definition["patches"]]


@pytest.mark.parametrize(("files", "found"), [
    (["hl2/gameinfo.txt", "episodic/gameinfo.txt", "hl2_complete/gameinfo.txt"],
     [["half-life-2", "half-life-2-episodic"], ["half-life-2-complete"]]),
    (["hl2/gameinfo.txt", "episodic/gameinfo.txt"], [["half-life-2", "half-life-2-episodic"]]),
    (["hl2/gameinfo.txt", "episodic/gameinfo.txt", "hl2_complete/bin/libclient.dylib"],
     [["half-life-2", "half-life-2-episodic"]]),
], ids=["20th-anniversary", "before-20th-anniversary", "complete-patch-left-after-a-downgrade"])
def test_finds_half_life_2_complete_only_with_valves_files(mock_steam_library, files, found):
    for file in files:
        touch(mock_steam_library / "Half-Life 2" / file)

    games = [game for game in GameDetector([mock_steam_library]).scan() if game.path.name == "Half-Life 2"]

    assert [[comp.id for comp in game.components] for game in games] == found


@pytest.mark.parametrize(("folder", "comp_id", "files", "status"), [
    ("Half-Life", "goldsrc-engine", PATCHED_ENGINE, PATCHED),
    ("Half-Life", "goldsrc-engine", ["libxash.dylib", "SDL2.framework/SDL2"], UNPATCHED),
    ("Half-Life", "goldsrc-engine", ["libxash.dylib", "libmenu.dylib"], UNPATCHED),
    ("Half-Life", "half-life", [*PATCHED_ENGINE, "valve/dlls/hl_arm64.dylib", "valve/cl_dlls/client_arm64.dylib"],
     PATCHED),
    ("Half-Life", "half-life", [*PATCHED_ENGINE, "valve/dlls/hl_arm64.dylib"], UNPATCHED),
    ("Half-Life", "half-life", [*PATCHED_ENGINE, "valve/dlls/hl.dylib", "valve/cl_dlls/client.dylib"], UNPATCHED),
    ("Half-Life", "half-life", ["valve/dlls/hl_arm64.dylib", "valve/cl_dlls/client_arm64.dylib"], UNPATCHED),
    ("Half-Life 2", "half-life-2", ["hl2/bin/libclient.dylib", "hl2/bin/libserver.dylib"], PATCHED),
    ("Half-Life 2", "half-life-2", ["hl2/bin/libclient.dylib"], UNPATCHED),
    ("Half-Life 2", "half-life-2", ["hl2/bin/client.dylib", "hl2/bin/server.dylib"], UNPATCHED),
    ("Half-Life 2", "half-life-2-complete", ["hl2_complete/gameinfo.txt", "hl2_complete/bin/libclient.dylib",
                                             "hl2_complete/bin/libserver.dylib"], PATCHED),
    ("Half-Life 2", "half-life-2-complete", ["hl2_complete/gameinfo.txt", "hl2_complete/bin/client.dylib",
                                             "hl2_complete/bin/server.dylib"], UNPATCHED),
    ("Half-Life 2", "half-life-source-complete", ["hl2_complete/gameinfo.txt", "hl1/bin/libclient.dylib",
                                                  "hl1/bin/libserver.dylib", "hl1/bin/libgamepadui.dylib"], PATCHED),
    ("Half-Life 2", "half-life-source-complete", ["hl2_complete/gameinfo.txt", "hl1/bin/libclient.dylib",
                                                  "hl1/bin/libserver.dylib"], UNPATCHED),
], ids=["engine", "engine-without-menu", "engine-without-sdl2", "mod", "mod-without-client", "mod-original",
        "mod-without-engine",
        "source", "source-without-server", "source-original", "complete", "complete-original",
        "half-life-source", "half-life-source-left-by-the-older-build"])
def test_detects_whether_a_component_is_already_patched(mock_steam_library, folder, comp_id, files, status):
    for file in files:
        touch(mock_steam_library / folder / file)
    (mock_steam_library / folder / LAUNCHERS[folder]).write_bytes(STEAM_LAUNCHER)

    components = components_by_id(GameDetector([mock_steam_library]).scan())

    assert components[comp_id].status == status


def test_a_component_counts_as_patched_with_any_of_its_patches(mock_steam_library, definitions, mocker):
    [classic] = definitions["portal"]["patches"]
    definitions["portal"]["patches"].append({**classic, "id": "anniversary", "patched_files": ["bin/libtometal.dylib"]})
    mocker.patch("patcher.core.game_detector.load_components_config", return_value=definitions)
    touch(mock_steam_library / "Portal" / "portal" / "bin" / "libtometal.dylib")
    (mock_steam_library / "Portal" / "hl2.sh").write_bytes(STEAM_LAUNCHER)

    components = components_by_id(GameDetector([mock_steam_library]).scan())

    assert components["portal"].status == PATCHED


@pytest.mark.parametrize(("launcher", "status"), [
    (STEAM_LAUNCHER, PATCHED),
    (VALVES_SCRIPT, UNPATCHED),
    (None, UNPATCHED),
], ids=["steam-launcher", "valves-script", "missing"])
def test_a_game_needs_patching_again_when_steam_replaces_the_launcher(mock_steam_library, launcher, status):
    for file in [*PATCHED_ENGINE, "valve/dlls/hl_arm64.dylib", "valve/cl_dlls/client_arm64.dylib"]:
        touch(mock_steam_library / "Half-Life" / file)
    for file in ["hl2/bin/libclient.dylib", "hl2/bin/libserver.dylib"]:
        touch(mock_steam_library / "Half-Life 2" / file)
    if launcher:
        for folder, name in LAUNCHERS.items():
            (mock_steam_library / folder / name).write_bytes(launcher)

    components = components_by_id(GameDetector([mock_steam_library]).scan())

    assert {comp_id: components[comp_id].status for comp_id in ["goldsrc-engine", "half-life", "half-life-2"]} == {
        "goldsrc-engine": status, "half-life": status, "half-life-2": status}


@pytest.mark.parametrize(("folder", "file", "found"), [
    ("Half-Life 2 Deathmatch", "hl2mp/gameinfo.txt", True),
    ("Day of Defeat Source", "dod/gameinfo.txt", True),
    ("Counter-Strike Source", "cstrike/gameinfo.txt", True),
    ("Counter-Strike Source", "cstrike/maps/de_dust2.bsp", False),
    ("Half-Life 2", "hl2/gameinfo.txt", False),
    ("Portal", "portal/gameinfo.txt", False),
    ("Half-Life", "valve/liblist.gam", False),
], ids=["hl2dm", "dods", "css", "css-without-gameinfo", "hl2", "portal", "half-life"])
def test_finds_only_multiplayer_games_by_gameinfo_when_the_launcher_is_missing(tmp_path, folder, file, found):
    touch(tmp_path / folder / file)

    games = GameDetector([tmp_path]).scan()

    assert [game.path for game in games] == ([tmp_path / folder] if found else [])


@pytest.mark.parametrize(("game_id", "components", "message"), [
    ("portal", ["portal", "portal-2"], "Unknown components listed by games: portal-2$"),
    ("half-life-2-complete", ["half-life-2-complete", "half-life-2"], "Components listed more than once: half-life-2$"),
], ids=["unknown-component", "listed-twice"])
def test_rejects_broken_component_lists(tmp_path, mocker, game_id, components, message):
    games = [replace(game, components=components) if game.id == game_id else game for game in load_games_config()]
    mocker.patch("patcher.core.game_detector.load_games_config", return_value=games)

    with pytest.raises(ValueError, match=message):
        GameDetector([tmp_path])


@pytest.mark.parametrize(("comp_id", "changes", "message"), [
    ("day-of-defeat-source", {"requires": {"downgraded": {"half-life-2-episode-two": {}}}},
     "Patches requiring unknown components or patches: day-of-defeat-source/source-engine$"),
    ("half-life", {"requires": {"patched": {"goldsrc-engine": ["xash3d"]}}},
     "Patches requiring unknown components or patches: half-life/hlsdk-portable$"),
    ("half-life", {"requires": {"dowgraded": {}}},
     "Invalid patch hlsdk-portable in Half-Life: .*unexpected keyword argument 'dowgraded'"),
    ("half-life", {"steps": [{"type": "svn-fetcher"}]},
     "Invalid patch hlsdk-portable in Half-Life: Unknown step type: 'svn-fetcher'$"),
    ("half-life", {"steps": [{"type": "git-fetcher", "brnch": "hlfixed"}]},
     "Invalid patch hlsdk-portable in Half-Life: .*unexpected keyword argument 'brnch'"),
    ("half-life", {"dependson": []}, "Invalid patch hlsdk-portable in Half-Life: .*unexpected keyword .* 'dependson'"),
], ids=["unknown-component", "unknown-patch", "unknown-requirement", "unknown-step-type", "unknown-step-field",
        "unknown-patch-field"])
def test_rejects_broken_patch_data(tmp_path, definitions, mocker, comp_id, changes, message):
    definitions[comp_id]["patches"][0].update(changes)
    mocker.patch("patcher.core.game_detector.load_components_config", return_value=definitions)

    with pytest.raises(ValueError, match=message):
        GameDetector([tmp_path])
