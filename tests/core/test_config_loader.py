import json

import pytest

from patcher.core import EngineType, GameConfig
from patcher.core.config_loader import load_components_config, load_games_config

HALF_LIFE = {"id": "half-life", "folder": "Half-Life", "install_marker": "hl_osx", "launcher": "hl.sh",
             "engine_type": "GoldSrc", "components": ["goldsrc-engine", "half-life"]}


def write(data_dir, file_name, data):
    (data_dir / file_name).parent.mkdir(parents=True, exist_ok=True)
    (data_dir / file_name).write_text(json.dumps(data), encoding="utf-8")


@pytest.fixture
def data_dir(tmp_path, mocker):
    mocker.patch("patcher.core.config_loader.DATA_DIR", tmp_path)
    return tmp_path


def test_turns_each_game_into_a_game_config(data_dir):
    write(data_dir, "games.json", [
        HALF_LIFE,
        {"id": "day-of-defeat-source", "folder": "Day of Defeat Source", "install_marker": "hl2_osx",
         "launcher": "hl2.sh", "engine_type": "Source", "components": ["day-of-defeat-source"],
         "fallback_marker": "gameinfo.txt"},
    ])

    assert load_games_config() == [
        GameConfig("half-life", "Half-Life", "hl_osx", "hl.sh", EngineType.GOLDSRC, ["goldsrc-engine", "half-life"]),
        GameConfig("day-of-defeat-source", "Day of Defeat Source", "hl2_osx", "hl2.sh", EngineType.SOURCE,
                   ["day-of-defeat-source"], "gameinfo.txt"),
    ]


def test_returns_each_component_with_its_patches_in_the_order_it_lists_them(data_dir):
    hlsdk = {"name": "FWGS/hlsdk-portable", "requires": {"patched": {"goldsrc-engine": ["xash3d-fwgs"]}},
             "steps": [{"type": "patch", "patch_dir_name": "hlsdk"}]}
    classic, anniversary = [{"name": name, "steps": [{"type": "patch", "patch_dir_name": name.split("/")[1]}]}
                            for name in ["nillerusr/source-engine", "Yash-Singh1/source-engine-anniversary"]]
    write(data_dir, "components/half-life.json", {"name": "Half-Life", "subfolder": "valve",
                                                  "patches": ["hlsdk-portable"]})
    write(data_dir, "components/portal.json", {"name": "Portal", "subfolder": "portal",
                                               "patches": ["source-engine-anniversary", "source-engine"]})
    write(data_dir, "patches/half-life/hlsdk-portable.json", hlsdk)
    write(data_dir, "patches/portal/source-engine.json", classic)
    write(data_dir, "patches/portal/source-engine-anniversary.json", anniversary)
    (data_dir / "components" / ".DS_Store").write_bytes(b"\x00\x00\x00\x01Bud1")

    assert load_components_config() == {
        "half-life": {"id": "half-life", "name": "Half-Life", "subfolder": "valve",
                      "patches": [{**hlsdk, "id": "hlsdk-portable"}]},
        "portal": {"id": "portal", "name": "Portal", "subfolder": "portal",
                   "patches": [{**anniversary, "id": "source-engine-anniversary"}, {**classic, "id": "source-engine"}]},
    }


def test_puts_the_steps_of_a_macro_in_place_of_the_step_that_names_it(data_dir):
    write(data_dir, "macros/engine-dependencies.json", [
        {"type": "url-fetcher", "url": "https://zlib.net/zlib.tar.gz", "destination": "downloads/zlib.tar.gz"},
        {"type": "url-fetcher", "url": "https://libsdl.org/SDL2.tar.gz", "destination": "downloads/SDL2.tar.gz"},
    ])
    write(data_dir, "components/portal.json", {"name": "Portal", "subfolder": "portal", "patches": ["source-engine"]})
    write(data_dir, "patches/portal/source-engine.json", {"name": "nillerusr/source-engine", "steps": [
        {"type": "git-fetcher", "patch_dir_name": "source-engine"},
        {"macro": "engine-dependencies", "patch_dir_name": "source-engine"},
        {"type": "patch", "patch_dir_name": "source-engine"},
    ]})

    [patch] = load_components_config()["portal"]["patches"]

    assert patch["steps"] == [
        {"type": "git-fetcher", "patch_dir_name": "source-engine"},
        {"type": "url-fetcher", "url": "https://zlib.net/zlib.tar.gz", "destination": "downloads/zlib.tar.gz",
         "patch_dir_name": "source-engine"},
        {"type": "url-fetcher", "url": "https://libsdl.org/SDL2.tar.gz", "destination": "downloads/SDL2.tar.gz",
         "patch_dir_name": "source-engine"},
        {"type": "patch", "patch_dir_name": "source-engine"},
    ]
