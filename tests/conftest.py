import dataclasses
import gc
import io

import customtkinter as ctk
import pytest

from patcher.core import CommandExecutor, Component, EngineType, Patch, PatchSettings, PatchStatus, StepContext

PATCH_DEFAULTS = {"id": "source-engine", "name": "nillerusr/source-engine", "patched_files": [], "steps": []}


@pytest.fixture
def mock_steam_library(tmp_path):
    steam_lib = tmp_path / "SteamLibrary"
    steam_lib.mkdir()

    goldsrc_dir = steam_lib / "Half-Life"
    goldsrc_dir.mkdir()
    (goldsrc_dir / "hl_osx").touch()

    hl2_dir = steam_lib / "Half-Life 2"
    hl2_dir.mkdir()
    (hl2_dir / "hl2_osx").touch()

    portal_dir = steam_lib / "Portal"
    portal_dir.mkdir()
    (portal_dir / "hl2_osx").touch()

    hl2dm_dir = steam_lib / "Half-Life 2 Deathmatch" / "hl2mp"
    hl2dm_dir.mkdir(parents=True)
    (hl2dm_dir / "gameinfo.txt").touch()

    dods_dir = steam_lib / "Day of Defeat Source" / "dod"
    dods_dir.mkdir(parents=True)
    (dods_dir / "gameinfo.txt").touch()

    css_dir = steam_lib / "Counter-Strike Source" / "cstrike"
    css_dir.mkdir(parents=True)
    (css_dir / "gameinfo.txt").touch()

    return steam_lib


@pytest.fixture
def patch_settings(tmp_path):
    settings = PatchSettings(working_dir=tmp_path / "working_dir", script_dir=tmp_path / "script_dir")
    settings.working_dir.mkdir()
    (settings.script_dir / "data" / "fixes" / "src").mkdir(parents=True)
    return settings


@pytest.fixture
def step_context(patch_settings, mock_steam_library):
    return StepContext(
        working_dir=patch_settings.working_dir,
        script_dir=patch_settings.script_dir,
        game_paths={path.name: path for path in mock_steam_library.iterdir()},
        patch_mode=patch_settings.patch_mode,
        executor=CommandExecutor(patch_settings.working_dir),
    )


@pytest.fixture
def make_component():
    def factory(name="Test", subfolder="test", engine_type=EngineType.SOURCE, status=PatchStatus.NEEDS_PATCH,
                **fields):
        patch_fields = {field.name for field in dataclasses.fields(Patch)} - {"id", "name"}
        patch = Patch(**{**PATCH_DEFAULTS, **{key: fields.pop(key) for key in patch_fields & fields.keys()}})
        fields.setdefault("id", name.lower().replace(" ", "-"))
        return Component(name=name, subfolder=subfolder, engine_type=engine_type, status=status, patches=[patch],
                         **fields)

    return factory


@pytest.fixture
def tk_root():
    root = ctk.CTk()
    root.withdraw()
    yield root
    root.update()
    root.destroy()
    gc.collect()


@pytest.fixture
def mock_run_command(mocker):
    class MockProcess:
        def __init__(self, args, returncode=0, stdout="mock_stdout", stderr="mock_stderr"):
            self.args = args
            self.returncode = returncode
            self._stdout = stdout
            self._stderr = stderr
            self.stdout = io.StringIO(stdout)

        def communicate(self):
            return self._stdout, self._stderr

        def wait(self):
            return self.returncode

        def poll(self):
            return self.returncode

        def terminate(self):
            pass

    def mock_popen(cmd, *args, **kwargs):
        mock_popen.commands.append((cmd, kwargs.get("cwd")))
        return MockProcess(cmd)

    mock_popen.commands = []
    mocker.patch("subprocess.Popen", side_effect=mock_popen)
    return mock_popen
