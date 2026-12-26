from pathlib import Path

import pytest

from patcher.core import SteamLibraries

STEAM = Path("Library/Application Support/Steam")


@pytest.fixture
def home(tmp_path, mocker):
    mocker.patch("pathlib.Path.home", return_value=tmp_path)
    (tmp_path / STEAM / "config").mkdir(parents=True)
    return tmp_path


def add_library(path):
    (path / "steamapps" / "common").mkdir(parents=True)
    return path / "steamapps" / "common"


def write_list(home, *paths):
    entries = "".join(f'\t"{number}"\n\t{{\n\t\t"path"\t\t"{path}"\n\t\t"label"\t\t""\n'
                      f'\t\t"apps"\n\t\t{{\n\t\t\t"220"\t\t"5750339033"\n\t\t}}\n\t}}\n'
                      for number, path in enumerate(paths))
    (home / STEAM / "config" / "libraryfolders.vdf").write_text(f'"libraryfolders"\n{{\n{entries}}}\n')


def test_finds_every_library_in_steams_list_that_is_there(home):
    default, external = add_library(home / STEAM), add_library(home / 'Gordon "G" \\ Games')
    write_list(home, home / STEAM, home / "Unplugged", f'{home}/Gordon \\"G\\" \\\\ Games')

    assert SteamLibraries.find() == [default, external]


@pytest.mark.parametrize("content", [None, b"", b"\xff\xfe"], ids=["missing", "empty", "unreadable"])
def test_falls_back_to_the_default_library_without_a_list(home, content):
    default = add_library(home / STEAM)
    if content is not None:
        (home / STEAM / "config" / "libraryfolders.vdf").write_bytes(content)

    assert SteamLibraries.find() == [default]


def test_finds_nothing_without_steam(home):
    assert SteamLibraries.find() == []
