import os
from pathlib import Path

import pytest

from patcher.core import SteamIcons

CACHE = Path("Library/Application Support/Steam/appcache/librarycache")


@pytest.fixture
def opposing_force(tmp_path, mocker):
    mocker.patch("pathlib.Path.home", return_value=tmp_path)
    folder = tmp_path / CACHE / "50"
    folder.mkdir(parents=True)
    return folder


def test_finds_the_newest_icon_among_the_other_artwork(opposing_force):
    old, new = opposing_force / f"{'a' * 40}.jpg", opposing_force / f"{'0' * 40}.jpg"
    for modified, path in enumerate([old, new, opposing_force / "header.jpg"], start=1):
        path.touch()
        os.utime(path, (modified, modified))

    assert SteamIcons.find(50) == new


def test_finds_nothing_when_steam_has_no_icon_for_the_game(opposing_force):
    (opposing_force / "header.jpg").touch()

    assert SteamIcons.find(50) is None
    assert SteamIcons.find(0) is None
