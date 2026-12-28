import json
import logging
import os
import shutil
import subprocess
import zipfile
from contextlib import nullcontext
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from patcher.core import (AppConfig, EngineType, Game, GitFetchStepConfig, PatchMode, PatchStatus, Patcher,
                          StepConfig)
from patcher.core.pipeline import STEP_REGISTRY, BaseStep, step

HLSDK_URL = "https://github.com/FWGS/hlsdk-portable"
REAL_POPEN = subprocess.Popen


def steps(*step_types):
    return [StepConfig(step_type, tags=["heavy"] if step_type == "build" else []) for step_type in step_types]


def ran(events):
    return [event[1:] for event in events if event[0] == "run"]


def stop_then_run(patcher, component, cmd):
    def action(context, game, comp):
        if comp.name == component:
            patcher.stop()
            context.executor.run(cmd)

    return action


@pytest.fixture
def events():
    return []


@pytest.fixture
def actions():
    return {}


@pytest.fixture(autouse=True)
def fake_steps(mocker, events, actions):
    mocker.patch.dict(STEP_REGISTRY)
    for type_name, can_interrupt in [("fetch", True), ("build", True), ("install", False)]:
        @step(type_name, config=StepConfig)
        class FakeStep(BaseStep):
            interruptible = can_interrupt

            def execute(self, game, comp, step_config):
                events.append(("run", comp.name, step_config.type))
                if step_config.type in actions:
                    actions[step_config.type](self.context, game, comp)


@pytest.fixture
def make_patcher(patch_settings, mock_run_command, events):
    def factory():
        return Patcher(patch_settings, AppConfig(), [],
                       component_callback=lambda comp: events.append(("component", comp.name)),
                       step_callback=lambda current, total, tags: events.append(("step", current, total, *tags)),
                       stage_callback=lambda stage: events.append(("stage", stage)))

    return factory


@pytest.fixture
def games(mock_steam_library, make_component):
    games = [
        Game("Half-Life", mock_steam_library / "Half-Life", EngineType.GOLDSRC, [
            make_component("GoldSrc Engine", "", EngineType.GOLDSRC, steps=steps("fetch", "build", "install")),
            make_component("Half-Life", "valve", EngineType.GOLDSRC, PatchStatus.ALREADY_PATCHED, steps=steps("fetch")),
            make_component("Opposing Force", "gearbox", EngineType.GOLDSRC, steps=steps("fetch", "install")),
        ]),
        Game("Portal", mock_steam_library / "Portal", EngineType.SOURCE, [
            make_component("Portal", "portal", EngineType.SOURCE, PatchStatus.ALREADY_PATCHED, steps=steps("install")),
        ]),
        Game("Half-Life 2", mock_steam_library / "Half-Life 2", EngineType.SOURCE, [
            make_component("Half-Life 2", "hl2", EngineType.SOURCE, steps=steps("build", "install")),
        ]),
    ]
    for game in games:
        for comp in game.components:
            (game.path / comp.subfolder).mkdir(exist_ok=True)
    return games


@pytest.fixture
def documents(mocker, tmp_path):
    mocker.patch("pathlib.Path.home", return_value=tmp_path / "home")
    clock = mocker.patch("patcher.core.patcher.datetime")
    clock.now.return_value = datetime(2026, 9, 27, 18, 30, tzinfo=timezone.utc)
    return tmp_path / "home" / "Documents"


@pytest.fixture
def patched_launcher(games, actions):
    launcher = games[0].path / "hl_osx"
    launcher.write_bytes(b"valve launcher")
    actions["install"] = lambda context, game, comp: (game.path / "hl_osx").write_bytes(b"xash3d launcher")
    return launcher


@pytest.fixture
def real_ditto(mocker, mock_run_command):
    mocker.patch("subprocess.Popen", side_effect=lambda cmd, *args, **kwargs: (
        REAL_POPEN(cmd, *args, **kwargs) if cmd[0] == "ditto" else mock_run_command(cmd, *args, **kwargs)))


def test_runs_every_step_of_the_components_that_need_patching_in_order(games, make_patcher, events):
    make_patcher().run(games)

    assert events == [
        ("stage", "prepare"),
        ("component", "GoldSrc Engine"),
        ("step", 1, 3), ("run", "GoldSrc Engine", "fetch"),
        ("step", 2, 3, "heavy"), ("run", "GoldSrc Engine", "build"),
        ("step", 3, 3), ("run", "GoldSrc Engine", "install"),
        ("component", "Opposing Force"),
        ("step", 1, 2), ("run", "Opposing Force", "fetch"),
        ("step", 2, 2), ("run", "Opposing Force", "install"),
        ("component", "Half-Life 2"),
        ("step", 1, 2, "heavy"), ("run", "Half-Life 2", "build"),
        ("step", 2, 2), ("run", "Half-Life 2", "install"),
    ]


def test_counts_the_components_announced_during_the_run(games, make_patcher, events):
    patcher = make_patcher()

    total = patcher.count_components(games)
    patcher.run(games)

    assert total == [event[0] for event in events].count("component") == 3


def test_all_steps_of_a_run_share_one_context(patch_settings, games, actions, mock_run_command):
    patch_settings.patch_mode = PatchMode.STABLE
    detected_games = [replace(games[0], path=Path("/Volumes/Games/common/Half-Life 2"))]
    contexts = []
    actions["install"] = lambda context, game, comp: contexts.append(context)
    patcher = Patcher(patch_settings, AppConfig(), detected_games)

    patcher.run(games)

    context = contexts[0]
    assert len(contexts) == 3
    assert all(other is context for other in contexts)
    assert context.executor is patcher.executor
    assert (context.working_dir, context.script_dir, context.game_paths, context.patch_mode) == (
        patch_settings.working_dir, patch_settings.script_dir,
        {"Half-Life 2": Path("/Volumes/Games/common/Half-Life 2")}, PatchMode.STABLE,
    )


def test_starts_from_an_empty_working_dir_with_a_venv_for_the_build_tools(patch_settings, make_patcher,
                                                                          mock_run_command):
    working_dir = patch_settings.working_dir
    (working_dir / "hlsdk-portable-hlfixed").mkdir()
    patch_settings.keep_working_dir = True

    make_patcher().run([])

    assert list(working_dir.iterdir()) == []
    assert mock_run_command.commands[1:] == [
        (["python3", "-m", "venv", str(working_dir / "buildvenv")], None),
        ([str(working_dir / "buildvenv" / "bin" / "pip"), "install", "-r",
          str(patch_settings.script_dir / "requirements-buildvenv.txt")], None),
    ]


def test_venv_is_created_from_the_standalone_python_when_provided(patch_settings, mock_run_command, tmp_path):
    standalone_python = tmp_path / "python" / "bin" / "python3"
    patcher = Patcher(patch_settings, AppConfig(python_bin=standalone_python), [])

    patcher.run([])

    assert mock_run_command.commands[1] == (
        [str(standalone_python), "-m", "venv", str(patch_settings.working_dir / "buildvenv")], None
    )


@pytest.mark.parametrize("keep", [False, True], ids=["remove", "keep"])
def test_removes_the_working_dir_afterwards_unless_told_to_keep_it(patch_settings, games, make_patcher, keep):
    patch_settings.keep_working_dir = keep

    make_patcher().run(games)

    assert patch_settings.working_dir.exists() is keep


@pytest.mark.parametrize("error", [None, RuntimeError("Build failed")], ids=["finished", "failed"])
def test_keeps_the_mac_awake_only_while_patching(games, make_patcher, actions, mocker, mock_run_command, error):
    processes = []
    awake = []

    def popen(cmd, *args, **kwargs):
        if cmd[0] != "caffeinate":
            return mock_run_command(cmd, *args, **kwargs)
        processes.append(REAL_POPEN(cmd, *args, **kwargs))
        return processes[-1]

    def build(context, game, comp):
        awake.append(processes[0].poll() is None)
        if error:
            raise error

    mocker.patch("subprocess.Popen", side_effect=popen)
    actions["build"] = build

    with pytest.raises(RuntimeError, match="Build failed") if error else nullcontext():
        make_patcher().run(games)

    [process] = processes
    assert process.args == ["caffeinate", "-i", "-w", str(os.getpid())]
    assert set(awake) == {True}
    assert process.returncode is not None


def test_a_failing_step_ends_the_run(games, make_patcher, actions, events):
    def fail(context, game, comp):
        raise subprocess.CalledProcessError(1, ["./waf", "build"])

    actions["build"] = fail

    with pytest.raises(subprocess.CalledProcessError):
        make_patcher().run(games)

    assert ran(events) == [("GoldSrc Engine", "fetch"), ("GoldSrc Engine", "build")]


def test_keeps_a_timeline_of_the_steps_up_to_the_one_that_failed(games, make_patcher, actions):
    def fail_on_half_life_2(context, game, comp):
        if comp.name == "Half-Life 2":
            raise subprocess.CalledProcessError(1, ["./waf", "build"])

    actions["build"] = fail_on_half_life_2
    patcher = make_patcher()

    with pytest.raises(subprocess.CalledProcessError):
        patcher.run(games)

    assert [(r.game.name, r.component.name, r.number, r.total, r.config.type) for r in patcher.timeline] == [
        ("Half-Life", "GoldSrc Engine", 1, 3, "fetch"),
        ("Half-Life", "GoldSrc Engine", 2, 3, "build"),
        ("Half-Life", "GoldSrc Engine", 3, 3, "install"),
        ("Half-Life", "Opposing Force", 1, 2, "fetch"),
        ("Half-Life", "Opposing Force", 2, 2, "install"),
        ("Half-Life 2", "Half-Life 2", 1, 2, "build"),
    ]
    *finished, failed = patcher.timeline
    assert all(r.started <= r.finished <= after.started for r, after in zip(finished, patcher.timeline[1:]))
    assert failed.finished is None


def test_stop_lets_a_non_interruptible_step_finish_and_starts_no_other(games, make_patcher, actions, events,
                                                                       mock_run_command):
    patcher = make_patcher()
    relink = ["install_name_tool", "-change", "@rpath/libSDL2.dylib", "@loader_path/libSDL2.dylib", "xash3d"]
    actions["install"] = stop_then_run(patcher, "GoldSrc Engine", relink)

    with pytest.raises(RuntimeError, match="Execution stopped by user"):
        patcher.run(games)

    assert mock_run_command.commands[-1] == (relink, None)
    assert ran(events)[-1] == ("GoldSrc Engine", "install")


def test_stop_cuts_off_an_interruptible_step_even_after_a_non_interruptible_one(games, make_patcher, actions, events,
                                                                                mock_run_command):
    patcher = make_patcher()
    clone = ["git", "clone", HLSDK_URL]
    actions["fetch"] = stop_then_run(patcher, "Opposing Force", clone)

    with pytest.raises(RuntimeError, match="Execution stopped by user"):
        patcher.run(games)

    assert clone not in [cmd for cmd, _ in mock_run_command.commands]
    assert ran(events)[-1] == ("Opposing Force", "fetch")


def test_leaves_the_patch_details_in_the_folder_of_each_patched_component(games, make_patcher, documents, mocker):
    mocker.patch("patcher.__version__", "3.5")

    make_patcher().run(games)

    details = {path.relative_to(game.path.parent): json.loads(path.read_text())
               for game in games for path in game.path.rglob("patchinfo.json")}
    assert details == dict.fromkeys([
        Path("Half-Life/patchinfo.json"), Path("Half-Life/gearbox/patchinfo.json"),
        Path("Half-Life 2/hl2/patchinfo.json"),
    ], {"patch": "source-engine", "repository": "nillerusr/source-engine", "commit": None, "hlpatcher_version": "3.5",
        "date": "2026-09-27"})


def test_the_patch_details_name_the_built_commit_even_when_stopped_at_the_end(patch_settings, games, make_component,
                                                                              make_patcher, actions, mock_run_command):
    clone = GitFetchStepConfig("git-fetcher", url=HLSDK_URL, patch_dir_name="hlsdk-portable-hlfixed")
    half_life = make_component("Half-Life", "valve", EngineType.GOLDSRC, steps=[clone, *steps("build")])
    patcher = make_patcher()
    actions["build"] = lambda context, game, comp: patcher.stop()

    patcher.run([replace(games[0], components=[half_life])])

    assert mock_run_command.commands[-1] == (["git", "rev-parse", "HEAD"],
                                             str(patch_settings.working_dir / "hlsdk-portable-hlfixed"))
    assert json.loads((games[0].path / "valve" / "patchinfo.json").read_text())["commit"] == "mock_stdout"


def test_backs_up_the_games_being_patched_before_any_step_runs(patch_settings, games, make_patcher, documents,
                                                               patched_launcher):
    patch_settings.create_backup = True

    make_patcher().run(games)

    assert sorted(backup.name for backup in documents.iterdir()) == [
        "Half-Life 2 backup (2026-09-27)", "Half-Life backup (2026-09-27)",
    ]
    assert (documents / "Half-Life backup (2026-09-27)" / "hl_osx").read_bytes() == b"valve launcher"
    assert patched_launcher.read_bytes() == b"xash3d launcher"


def test_reports_the_backups_before_preparing_the_build_tools(patch_settings, games, make_patcher, documents,
                                                              patched_launcher, events):
    patch_settings.create_backup = True

    make_patcher().run([games[0]])

    assert events[:3] == [("stage", "backup"), ("stage", "prepare"), ("component", "GoldSrc Engine")]


def test_dates_the_backup_with_the_local_day(patch_settings, games, make_patcher, documents, patched_launcher,
                                             mocker):
    patch_settings.create_backup = True
    half_past_midnight_in_warsaw = datetime(2026, 9, 27, 22, 30, tzinfo=timezone.utc)
    clock = mocker.patch("patcher.core.patcher.datetime")
    clock.now.side_effect = lambda tz=None: half_past_midnight_in_warsaw.astimezone(tz or ZoneInfo("Europe/Warsaw"))

    make_patcher().run([games[0]])

    assert [backup.name for backup in documents.iterdir()] == ["Half-Life backup (2026-09-28)"]


@pytest.mark.parametrize(("create_backup", "names"), [
    (False, ["Half-Life", "Portal", "Half-Life 2"]),
    (True, ["Portal"]),
], ids=["turned-off", "nothing-to-patch"])
def test_makes_no_backup_when_turned_off_or_nothing_needs_patching(patch_settings, games, make_patcher, documents,
                                                                   caplog, create_backup, names):
    patch_settings.create_backup = create_backup

    with caplog.at_level(logging.INFO):
        make_patcher().run([game for game in games if game.name in names])

    assert not documents.exists()
    assert "Creating backups..." not in caplog.messages


def test_patching_another_component_the_same_day_keeps_the_first_backup(patch_settings, games, make_component,
                                                                        make_patcher, documents, patched_launcher):
    patch_settings.create_backup = True
    half_life = games[0]
    make_patcher().run([half_life])

    blue_shift = make_component("Blue Shift", "bshift", EngineType.GOLDSRC, steps=steps("fetch"))
    (half_life.path / "bshift").mkdir()
    make_patcher().run([replace(half_life, components=[blue_shift])])

    assert (documents / "Half-Life backup (2026-09-27)" / "hl_osx").read_bytes() == b"valve launcher"


def test_a_compressed_backup_is_one_zip_of_the_game_folder(patch_settings, games, make_patcher, documents,
                                                           patched_launcher, real_ditto):
    patch_settings.create_backup = patch_settings.compress_backup = True
    documents.mkdir(parents=True)
    (documents / "Half-Life backup (2026-09-27) (incomplete).zip").write_bytes(b"cut short")

    make_patcher().run([games[0]])

    assert [backup.name for backup in documents.iterdir()] == ["Half-Life backup (2026-09-27).zip"]
    with zipfile.ZipFile(documents / "Half-Life backup (2026-09-27).zip") as archive:
        assert archive.read("Half-Life/hl_osx") == b"valve launcher"
    assert patched_launcher.read_bytes() == b"xash3d launcher"


@pytest.mark.parametrize("compress_first", [False, True], ids=["folder-then-zip", "zip-then-folder"])
def test_a_backup_from_the_same_day_is_kept_whatever_its_format(patch_settings, games, make_patcher, documents,
                                                                patched_launcher, real_ditto, compress_first):
    patch_settings.create_backup = True
    patch_settings.compress_backup = compress_first
    make_patcher().run([games[0]])
    first = [backup.name for backup in documents.iterdir()]

    patch_settings.compress_backup = not compress_first
    make_patcher().run([games[0]])

    assert [backup.name for backup in documents.iterdir()] == first


@pytest.mark.parametrize(("backup", "expected"), [
    (None, len(b"valve launcher")),
    ("Half-Life backup (2026-09-27)", 0),
    ("Half-Life backup (2026-09-27).zip", 0),
    ("Half-Life backup (2026-09-26)", len(b"valve launcher")),
], ids=["no-backup", "folder", "zip", "older-backup"])
def test_a_backup_needs_the_size_of_the_game_unless_there_is_one_from_today(games, documents, patched_launcher, backup,
                                                                            expected):
    (patched_launcher.parent / "broken_link").symlink_to("missing")
    if backup:
        (documents / backup).mkdir(parents=True)

    assert Patcher.backup_space(games[0]) == expected


def test_a_backup_cut_short_is_made_again_on_the_next_run(patch_settings, games, make_patcher, documents,
                                                          patched_launcher, mocker):
    patch_settings.create_backup = True
    copytree = shutil.copytree

    def run_out_of_space(source, destination, **kwargs):
        Path(destination).mkdir()
        (Path(destination) / "hl_osx").write_bytes(b"half copied")
        raise OSError(28, "No space left on device")

    mocker.patch("shutil.copytree", side_effect=run_out_of_space)
    with pytest.raises(OSError, match="No space left on device"):
        make_patcher().run([games[0]])

    mocker.patch("shutil.copytree", side_effect=copytree)
    make_patcher().run([games[0]])

    assert sorted(backup.name for backup in documents.iterdir()) == ["Half-Life backup (2026-09-27)"]
    assert (documents / "Half-Life backup (2026-09-27)" / "hl_osx").read_bytes() == b"valve launcher"
