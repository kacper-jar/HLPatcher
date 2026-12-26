import json

import pytest

from patcher.core import EngineType, GameConfig
from patcher.core.config_loader import DATA_DIR, load_components_config, load_games_config

HALF_LIFE = {"id": "half-life", "folder": "Half-Life", "install_marker": "hl_osx", "launcher": "hl.sh",
             "engine_type": "GoldSrc", "components": ["goldsrc-engine", "half-life"]}


def write(data_dir, file_name, data):
    (data_dir / file_name).parent.mkdir(exist_ok=True)
    (data_dir / file_name).write_text(json.dumps(data), encoding="utf-8")


@pytest.fixture
def data_dir(tmp_path, mocker):
    mocker.patch("patcher.core.config_loader.DATA_DIR", tmp_path)
    return tmp_path


def test_reads_the_data_folder_shipped_with_the_patcher(pytestconfig):
    assert DATA_DIR == pytestconfig.rootpath.resolve() / "data"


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


@pytest.mark.parametrize(("game", "error", "message"), [
    ({**HALF_LIFE, "engine_type": "Xash3D"}, ValueError, "'Xash3D' is not a valid EngineType"),
    ({**HALF_LIFE, "exe": "hl_osx"}, TypeError, "unexpected keyword argument 'exe'"),
    ({key: value for key, value in HALF_LIFE.items() if key != "install_marker"}, TypeError,
     "missing 1 required positional argument: 'install_marker'"),
], ids=["unknown-engine", "misspelled-field", "missing-field"])
def test_rejects_a_game_it_cannot_read(data_dir, game, error, message):
    write(data_dir, "games.json", [game])

    with pytest.raises(error, match=message):
        load_games_config()


def test_returns_each_component_as_written_under_its_file_name(data_dir):
    half_life = {"name": "Half-Life", "subfolder": "valve", "depends_on": ["goldsrc-engine"],
                 "steps": [{"type": "patch", "patch_dir_name": "hlsdk"}]}
    lost_coast = {"name": "Half-Life 2: Lost Coast", "subfolder": "lostcoast", "downgrade_group": "hl2",
                  "steps": [{"type": "patch", "patch_dir_name": "source-engine"}]}
    write(data_dir, "components/half-life.json", half_life)
    write(data_dir, "components/half-life-2-lost-coast.json", lost_coast)
    (data_dir / "components" / ".DS_Store").write_bytes(b"\x00\x00\x00\x01Bud1")

    assert load_components_config() == {"half-life": {**half_life, "id": "half-life"},
                                        "half-life-2-lost-coast": {**lost_coast, "id": "half-life-2-lost-coast"}}


def test_puts_the_steps_of_a_macro_in_place_of_the_step_that_names_it(data_dir):
    write(data_dir, "macros/engine-dependencies.json", [
        {"type": "url-fetcher", "url": "https://zlib.net/zlib.tar.gz", "destination": "downloads/zlib.tar.gz"},
        {"type": "url-fetcher", "url": "https://libsdl.org/SDL2.tar.gz", "destination": "downloads/SDL2.tar.gz"},
    ])
    write(data_dir, "components/portal.json", {"name": "Portal", "subfolder": "portal", "steps": [
        {"type": "git-fetcher", "patch_dir_name": "source-engine"},
        {"macro": "engine-dependencies", "patch_dir_name": "source-engine"},
        {"type": "patch", "patch_dir_name": "source-engine"},
    ]})

    assert load_components_config()["portal"]["steps"] == [
        {"type": "git-fetcher", "patch_dir_name": "source-engine"},
        {"type": "url-fetcher", "url": "https://zlib.net/zlib.tar.gz", "destination": "downloads/zlib.tar.gz",
         "patch_dir_name": "source-engine"},
        {"type": "url-fetcher", "url": "https://libsdl.org/SDL2.tar.gz", "destination": "downloads/SDL2.tar.gz",
         "patch_dir_name": "source-engine"},
        {"type": "patch", "patch_dir_name": "source-engine"},
    ]


def test_fails_loudly_on_a_macro_that_does_not_exist(data_dir):
    write(data_dir, "components/portal.json",
          {"name": "Portal", "subfolder": "portal", "steps": [{"macro": "engine-dependencies"}]})

    with pytest.raises(FileNotFoundError, match="engine-dependencies.json"):
        load_components_config()


@pytest.mark.parametrize(("loader", "file_name"), [
    (load_games_config, "games.json"),
    (load_components_config, "components/half-life.json"),
], ids=["games", "components"])
@pytest.mark.parametrize(("content", "error"), [
    (None, FileNotFoundError),
    ("[{", json.JSONDecodeError),
], ids=["missing", "broken"])
def test_fails_loudly_without_a_readable_data_file(data_dir, loader, file_name, content, error):
    if content is not None:
        (data_dir / file_name).parent.mkdir(exist_ok=True)
        (data_dir / file_name).write_text(content, encoding="utf-8")

    with pytest.raises(error):
        loader()
