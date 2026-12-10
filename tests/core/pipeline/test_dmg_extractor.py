import io
import shutil
import subprocess
from pathlib import Path

import pytest

from patcher.core import DmgExtractStepConfig, EngineType, Game
from patcher.core.pipeline.misc import DmgExtractorStep

SDL_CONFIG = DmgExtractStepConfig("dmg-extractor", patch_dir_name="xash3d-fwgs", image="3rdparty/SDL2-2.32.10.dmg",
                                  folder="SDL2.framework", output_dir="3rdparty")


@pytest.fixture
def checkout(step_context):
    checkout = step_context.working_dir / "xash3d-fwgs"
    (checkout / "3rdparty").mkdir(parents=True)
    (checkout / "3rdparty" / "SDL2-2.32.10.dmg").write_bytes(b"dmg")
    return checkout


@pytest.fixture
def extract(step_context, make_component):
    comp = make_component("GoldSrc Engine", "", engine_type=EngineType.GOLDSRC)
    game = Game("Half-Life", step_context.steam_library_path / "Half-Life", EngineType.GOLDSRC, [comp])
    return lambda: DmgExtractorStep(step_context).execute(game, comp, SDL_CONFIG)


@pytest.fixture
def sdl_disk_image(mocker, mock_run_command):
    def popen(cmd, *args, **kwargs):
        if cmd[:2] == ["hdiutil", "attach"]:
            framework = Path(cmd[cmd.index("-mountpoint") + 1]) / "SDL2.framework" / "Versions" / "A"
            framework.mkdir(parents=True)
            (framework / "SDL2").write_bytes(b"sdl")
        return mock_run_command(cmd, *args, **kwargs)

    mocker.patch("subprocess.Popen", side_effect=popen)
    return mock_run_command


def test_copies_the_folder_out_of_the_disk_image(checkout, extract, sdl_disk_image):
    extract()

    framework = checkout / "3rdparty" / "SDL2.framework"
    assert (framework / "Versions" / "A" / "SDL2").read_bytes() == b"sdl"

    commands = [cmd for cmd, _ in sdl_disk_image.commands]
    mount_point = commands[0][commands[0].index("-mountpoint") + 1]
    assert commands == [
        ["hdiutil", "attach", str(checkout / "3rdparty" / "SDL2-2.32.10.dmg"), "-nobrowse", "-readonly",
         "-mountpoint", mount_point],
        ["hdiutil", "detach", mount_point],
    ]
    assert Path(mount_point).name.startswith("HLPatcher-")
    assert not Path(mount_point).exists()
    assert sorted(path.name for path in checkout.iterdir()) == ["3rdparty"]


def test_detaches_the_image_when_the_copy_fails(checkout, extract, mock_run_command):
    with pytest.raises(FileNotFoundError):
        extract()

    attach, detach = (cmd for cmd, _ in mock_run_command.commands)
    assert detach == ["hdiutil", "detach", attach[attach.index("-mountpoint") + 1]]


def test_detaches_the_image_when_stopped_during_copy(step_context, checkout, extract, sdl_disk_image, mocker):
    def copy_and_stop(source, destination):
        step_context.executor.stop()
        return shutil.copytree(source, destination)

    step_shutil = mocker.patch("patcher.core.pipeline.misc.dmg_extractor_step.shutil")
    step_shutil.copytree.side_effect = copy_and_stop

    with pytest.raises(RuntimeError, match="Execution stopped by user"):
        extract()

    attach, detach = (cmd for cmd, _ in sdl_disk_image.commands)
    assert detach == ["hdiutil", "detach", attach[attach.index("-mountpoint") + 1]]
    assert step_context.executor.interruptible
    assert not (checkout / "3rdparty" / "SDL2.framework").exists()


def test_stops_when_the_image_does_not_mount(checkout, extract, mocker):
    commands = []

    def popen(cmd, *args, **kwargs):
        commands.append(cmd)
        process = mocker.Mock(args=cmd, stdout=io.StringIO("hdiutil: attach failed - image not recognized\n"))
        process.poll.return_value = 1 if cmd[:2] == ["hdiutil", "attach"] else 0
        return process

    mocker.patch("subprocess.Popen", side_effect=popen)

    with pytest.raises(subprocess.CalledProcessError):
        extract()

    assert [cmd[:2] for cmd in commands] == [["hdiutil", "attach"]]
    assert not (checkout / "3rdparty" / "SDL2.framework").exists()


def test_skips_a_folder_it_already_copied(checkout, extract, mock_run_command):
    (checkout / "3rdparty" / "SDL2.framework").mkdir()

    extract()

    assert mock_run_command.commands == []


def test_fails_without_the_disk_image(checkout, extract, mock_run_command):
    (checkout / "3rdparty" / "SDL2-2.32.10.dmg").unlink()

    with pytest.raises(FileNotFoundError, match="Disk image not found"):
        extract()

    assert mock_run_command.commands == []
