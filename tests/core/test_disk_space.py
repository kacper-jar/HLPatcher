import subprocess
from types import SimpleNamespace

import pytest

from patcher.core import DiskSpace


@pytest.mark.parametrize(("answer", "expected"), [
    ({"return_value": SimpleNamespace(stdout="3000\n")}, 3000),
    ({"return_value": SimpleNamespace(stdout="0\n")}, 2000),
    ({"return_value": SimpleNamespace(stdout="")}, 2000),
    ({"side_effect": subprocess.TimeoutExpired("osascript", 5)}, 2000),
    ({"side_effect": FileNotFoundError("osascript")}, 2000),
], ids=["more-than-free", "unsupported-disk", "script-failed", "timed-out", "no-osascript"])
def test_available_space_is_never_less_than_the_free_space(mocker, tmp_path, answer, expected):
    mocker.patch("shutil.disk_usage", return_value=SimpleNamespace(free=2000))
    mocker.patch("subprocess.run", **answer)

    assert DiskSpace(tmp_path).available == expected
