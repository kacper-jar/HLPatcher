import errno
import io
import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path

import pytest

from patcher.core.models import ArchiveInstallStepConfig, EngineType, Game, InstallStepConfig, SourceInstallStepConfig
from patcher.core.pipeline.installers import ArchiveInstallerStep, GenericInstaller, GoldSrcEngineInstaller, \
    SourceInstaller

HL_SCRIPT = b"#!/bin/bash\n\"${GAMEROOT}\"/hl_osx $@\n"
HL_LAUNCHER = b"\xcf\xfa\xed\xfehl launcher"
VALVE_SCRIPT = b"#!/bin/bash\nexec \"${GAMEROOT}\"/hl2_osx \"$@\"\n"
LAUNCHER = b"\xcf\xfa\xed\xfesteam launcher"


def write_zip(path, files):
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)


def write_tar(path, files):
    with tarfile.open(path, "w:gz") as archive:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))


def write_file(path, data=b""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


@pytest.fixture
def make_game(tmp_path, make_component):
    def factory(folder, subfolder, engine_type=EngineType.SOURCE):
        path = tmp_path / folder
        path.mkdir(exist_ok=True)
        return Game(folder, path, engine_type, [make_component(folder, subfolder, engine_type=engine_type)])

    return factory


def test_generic_installer_merges_the_build_output_into_the_game(step_context, make_game):
    game = make_game("Half-Life", "valve", EngineType.GOLDSRC)
    output = step_context.working_dir / "hlsdk-portable-hlfixed" / "output"
    write_file(output / "valve" / "dlls" / "hl_arm64.dylib", b"server")
    write_file(output / "valve" / "cl_dlls" / "client_arm64.dylib", b"client")
    write_file(game.path / "valve" / "liblist.gam", b"game info")

    config = InstallStepConfig("generic-installer", patch_dir_name="hlsdk-portable-hlfixed")
    GenericInstaller(step_context).execute(game, game.components[0], config)

    assert (game.path / "valve" / "dlls" / "hl_arm64.dylib").read_bytes() == b"server"
    assert (game.path / "valve" / "cl_dlls" / "client_arm64.dylib").read_bytes() == b"client"
    assert (game.path / "valve" / "liblist.gam").read_bytes() == b"game info"


@pytest.fixture
def xash_dir(step_context):
    path = step_context.working_dir / "xash3d-fwgs"
    write_file(path / "output" / "xash3d", b"xash3d launcher")
    write_file(path / "output" / "steam_launcher", HL_LAUNCHER)
    write_file(path / "output" / "libxash.dylib", b"engine")
    write_file(path / "3rdparty" / "SDL2.framework" / "Versions" / "A" / "SDL2", b"sdl")
    return path


def install_goldsrc_engine(step_context, game):
    GoldSrcEngineInstaller(step_context).execute(
        game, game.components[0], InstallStepConfig("goldsrc-engine-installer", patch_dir_name="xash3d-fwgs"))


def test_goldsrc_engine_installer_replaces_hl_osx_with_xash3d(step_context, make_game, xash_dir):
    game = make_game("Half-Life", "", EngineType.GOLDSRC)
    write_file(game.path / "hl_osx", b"valve launcher")

    install_goldsrc_engine(step_context, game)

    assert (game.path / "hl_osx").read_bytes() == b"xash3d launcher"
    assert not (game.path / "xash3d").exists()
    assert (game.path / "libxash.dylib").read_bytes() == b"engine"
    assert (game.path / "SDL2.framework" / "Versions" / "A" / "SDL2").read_bytes() == b"sdl"


def test_goldsrc_engine_installer_keeps_valves_script_and_puts_the_steam_launcher_in_its_place(step_context,
                                                                                               make_game, xash_dir):
    game = make_game("Half-Life", "", EngineType.GOLDSRC)
    write_file(game.path / "hl.sh", HL_SCRIPT)

    install_goldsrc_engine(step_context, game)

    assert (game.path / "hl_launcher.sh").read_bytes() == HL_SCRIPT
    assert (game.path / "hl.sh").read_bytes() == HL_LAUNCHER
    assert (game.path / "hl.sh").stat().st_mode & 0o777 == 0o755
    assert not (game.path / "steam_launcher").exists()


@pytest.mark.parametrize(("hl_sh", "kept_script"), [
    (HL_LAUNCHER, HL_SCRIPT),
    (HL_SCRIPT.replace(b"$@", b"\"$@\""), HL_SCRIPT.replace(b"$@", b"\"$@\"")),
], ids=["patched-before", "restored-by-steam"])
def test_goldsrc_engine_installer_patching_again_keeps_the_newest_valve_script(step_context, make_game, xash_dir,
                                                                               hl_sh, kept_script):
    game = make_game("Half-Life", "", EngineType.GOLDSRC)
    write_file(game.path / "hl.sh", hl_sh)
    write_file(game.path / "hl_launcher.sh", HL_SCRIPT)

    install_goldsrc_engine(step_context, game)

    assert (game.path / "hl_launcher.sh").read_bytes() == kept_script
    assert (game.path / "hl.sh").read_bytes() == HL_LAUNCHER


def test_goldsrc_engine_installer_needs_the_steam_launcher(step_context, make_game, xash_dir):
    game = make_game("Half-Life", "", EngineType.GOLDSRC)
    write_file(game.path / "hl.sh", HL_SCRIPT)
    (xash_dir / "output" / "steam_launcher").unlink()

    with pytest.raises(FileNotFoundError, match="Steam launcher not found"):
        install_goldsrc_engine(step_context, game)

    assert [p.name for p in game.path.iterdir()] == ["hl.sh"]
    assert (game.path / "hl.sh").read_bytes() == HL_SCRIPT


def test_goldsrc_engine_installer_leaves_the_game_untouched_without_xash3d(step_context, make_game):
    game = make_game("Half-Life", "", EngineType.GOLDSRC)
    write_file(step_context.working_dir / "xash3d-fwgs" / "output" / "libxash.dylib", b"engine")
    write_file(game.path / "hl_osx", b"valve launcher")

    with pytest.raises(FileNotFoundError, match="xash3d launcher not found"):
        GoldSrcEngineInstaller(step_context).execute(
            game, game.components[0], InstallStepConfig("goldsrc-engine-installer", patch_dir_name="xash3d-fwgs"))

    assert [p.name for p in game.path.iterdir()] == ["hl_osx"]
    assert (game.path / "hl_osx").read_bytes() == b"valve launcher"


@pytest.fixture
def download_dir(step_context):
    path = step_context.working_dir / "dejavu-fonts"
    path.mkdir()
    return path


@pytest.fixture
def install_archive(step_context, make_game):
    game = make_game("Counter-Strike Source", "cstrike")

    def run(pattern="*.ttf"):
        config = ArchiveInstallStepConfig("archive-installer", patch_dir_name="dejavu-fonts",
                                          output_dir="platform/resource/linux_fonts", file_pattern=pattern)
        ArchiveInstallerStep(step_context).execute(game, game.components[0], config)
        return game.path / "platform" / "resource" / "linux_fonts"

    return run


def test_archive_installer_copies_matching_files_from_a_zip(download_dir, install_archive):
    write_zip(download_dir / "archive.tmp", {
        "dejavu-fonts-ttf-2.37/ttf/DejaVuSans.ttf": b"sans",
        "dejavu-fonts-ttf-2.37/ttf/DejaVuSerif.ttf": b"serif",
        "dejavu-fonts-ttf-2.37/LICENSE": b"license",
    })

    fonts = install_archive()

    assert sorted(p.name for p in fonts.iterdir()) == ["DejaVuSans.ttf", "DejaVuSerif.ttf"]
    assert (fonts / "DejaVuSans.ttf").read_bytes() == b"sans"


def test_archive_installer_copies_matching_files_from_a_tarball(download_dir, install_archive):
    write_tar(download_dir / "archive.tmp", {"liberation-fonts-ttf-2.1.5/LiberationSans-Regular.ttf": b"sans"})

    fonts = install_archive()

    assert (fonts / "LiberationSans-Regular.ttf").read_bytes() == b"sans"


def test_archive_installer_refuses_a_download_that_is_not_an_archive(download_dir, install_archive):
    (download_dir / "archive.tmp").write_bytes(b"<html>Rate limit exceeded</html>")

    with pytest.raises(ValueError, match="Unsupported archive format"):
        install_archive()


def test_archive_installer_fails_when_nothing_matches(download_dir, install_archive):
    write_zip(download_dir / "archive.tmp", {"dejavu-fonts-ttf-2.37/ttf/DejaVuSans.ttf": b"sans"})

    with pytest.raises(ValueError, match=r"No files matching '\*\.otf'"):
        install_archive(pattern="*.otf")


def test_archive_installer_refuses_two_files_with_the_same_name(download_dir, install_archive):
    write_zip(download_dir / "archive.tmp", {
        "dejavu-fonts-ttf-2.37/ttf/DejaVuSans.ttf": b"sans",
        "dejavu-fonts-ttf-2.37/ttf-hinted/DejaVuSans.ttf": b"hinted sans",
    })

    with pytest.raises(ValueError, match="more than one file named DejaVuSans.ttf"):
        install_archive()


def test_archive_installer_needs_the_downloaded_archive(download_dir, install_archive):
    with pytest.raises(FileNotFoundError, match="Archive not found"):
        install_archive()


@pytest.mark.parametrize("write_archive", [write_zip, write_tar], ids=["zip", "tar"])
def test_archive_installer_keeps_entries_with_parent_paths_inside_the_output_folder(download_dir, install_archive,
                                                                                    tmp_path, write_archive):
    write_archive(download_dir / "archive.tmp", {"../../escaped.ttf": b"outside"})

    fonts = install_archive()

    assert (fonts / "escaped.ttf").read_bytes() == b"outside"
    assert list(tmp_path.rglob("escaped.ttf")) == [fonts / "escaped.ttf"]


def test_archive_installer_skips_links_in_a_tarball(download_dir, install_archive):
    with tarfile.open(download_dir / "archive.tmp", "w:gz") as archive:
        link = tarfile.TarInfo("fonts/Linked.ttf")
        link.type = tarfile.SYMTYPE
        link.linkname = "/etc/hosts"
        archive.addfile(link)
        font = tarfile.TarInfo("fonts/LiberationSans-Regular.ttf")
        font.size = 4
        archive.addfile(font, io.BytesIO(b"sans"))

    fonts = install_archive()

    assert [p.name for p in fonts.iterdir()] == ["LiberationSans-Regular.ttf"]


@pytest.fixture
def source_dir(step_context):
    path = step_context.working_dir / "source-engine"
    write_file(path / "output" / "steam_launcher", LAUNCHER)
    return path


def install_source(step_context, game, **fields):
    config = SourceInstallStepConfig("source-installer", patch_dir_name="source-engine", **fields)
    SourceInstaller(step_context).execute(game, game.components[0], config)


def test_source_installer_copies_engine_mod_and_third_party_libraries(step_context, make_game, source_dir,
                                                                      mock_run_command):
    game = make_game("Portal", "portal")
    write_file(source_dir / "output" / "bin" / "libtier0.dylib", b"tier0")
    write_file(source_dir / "output" / "portal" / "bin" / "libclient.dylib", b"client")
    write_file(source_dir / "output" / "hl2" / "bin" / "libclient.dylib", b"wrong build")
    write_file(source_dir / "thirdparty" / "install" / "lib" / "libz.1.3.1.dylib", b"zlib")

    install_source(step_context, game)

    assert (game.path / "bin" / "libtier0.dylib").read_bytes() == b"tier0"
    assert (game.path / "portal" / "bin" / "libclient.dylib").read_bytes() == b"client"
    assert not (game.path / "hl2").exists()
    assert (game.path / "bin" / "libz.1.3.1.dylib").read_bytes() == b"zlib"


def test_source_installer_installs_a_mod_from_another_games_build(step_context, make_game, source_dir,
                                                                  mock_run_command):
    game = make_game("Half-Life 2", "lostcoast")
    write_file(source_dir / "output" / "hl2" / "bin" / "libclient.dylib", b"client")
    write_file(source_dir / "output" / "lostcoast" / "bin" / "libclient.dylib", b"wrong build")

    install_source(step_context, game, install_from="hl2")

    assert (game.path / "lostcoast" / "bin" / "libclient.dylib").read_bytes() == b"client"
    assert not (game.path / "hl2").exists()


def test_source_installer_installs_the_extra_folders_of_one_build(step_context, make_game, source_dir,
                                                                  mock_run_command):
    game = make_game("Half-Life 2", "hl2_complete")
    for folder in ["hl2_complete", "hl2", "episodic", "lostcoast", "hl1"]:
        write_file(source_dir / "output" / folder / "bin" / "libclient.dylib", folder.encode())

    install_source(step_context, game, extra_folders=["hl2", "episodic", "lostcoast"])

    assert {folder: (game.path / folder / "bin" / "libclient.dylib").read_bytes()
            for folder in ["hl2_complete", "hl2", "episodic", "lostcoast"]} == {
               "hl2_complete": b"hl2_complete", "hl2": b"hl2", "episodic": b"episodic", "lostcoast": b"lostcoast"}
    assert not (game.path / "hl1").exists()


def test_source_installer_replaces_the_hl2_launcher(step_context, make_game, source_dir, mock_run_command):
    game = make_game("Half-Life 2", "hl2")
    write_file(source_dir / "output" / "hl2_launcher", b"new launcher")
    write_file(game.path / "hl2_osx", b"old launcher")

    install_source(step_context, game)

    assert (game.path / "hl2_osx").read_bytes() == b"new launcher"
    assert (game.path / "hl2_osx").stat().st_mode & 0o777 == 0o755


@pytest.mark.parametrize(("failing_copy", "hl2_osx"), [
    ("hl2_launcher", b"old launcher"),
    ("steam_launcher", b"new launcher"),
])
def test_source_installer_keeps_the_old_launchers_when_a_copy_fails(step_context, make_game, source_dir,
                                                                    mock_run_command, mocker, failing_copy, hl2_osx):
    game = make_game("Half-Life 2", "hl2")
    write_file(source_dir / "output" / "hl2_launcher", b"new launcher")
    write_file(game.path / "hl2_osx", b"old launcher")
    write_file(game.path / "hl2.sh", VALVE_SCRIPT)
    copy2 = shutil.copy2

    def copy_until_the_disk_fills(source, destination, **kwargs):
        if Path(source).name == failing_copy:
            Path(destination).write_bytes(b"half a launcher")
            raise OSError(errno.ENOSPC, "No space left on device")
        return copy2(source, destination, **kwargs)

    mocker.patch("shutil.copy2", side_effect=copy_until_the_disk_fills)

    with pytest.raises(OSError, match="No space left on device"):
        install_source(step_context, game)

    assert (game.path / "hl2_osx").read_bytes() == hl2_osx
    assert (game.path / "hl2.sh").read_bytes() == VALVE_SCRIPT
    assert not list(game.path.glob("*.hlpatcher-new"))


def build_library(path, install_name, *linked):
    source = write_file(path.with_suffix(".c"), b"int marker;\n")
    subprocess.run(["clang", "-dynamiclib", str(source), *map(str, linked), "-install_name", install_name,
                    "-o", str(path)], check=True, capture_output=True)
    source.unlink()
    return path


def links(library):
    lines = subprocess.run(["otool", "-L", str(library)], check=True, capture_output=True, text=True).stdout
    return [line.split(" (compatibility")[0].strip() for line in lines.splitlines()[1:]
            if not line.strip().startswith("/usr/lib/")]


def test_source_installer_points_every_built_library_at_the_copies_in_bin(step_context, make_game, tmp_path):
    built_in = tmp_path / "private" / "working_dir"
    (tmp_path / "symlinked").symlink_to(tmp_path / "private", target_is_directory=True)
    step_context.working_dir = tmp_path / "symlinked" / "working_dir"
    source = built_in / "source-engine"
    output = source / "output"
    thirdparty = source / "thirdparty" / "install" / "lib"
    zlib = build_library(thirdparty / "libz.1.dylib", f"{thirdparty}/libz.1.dylib")
    tier0 = build_library(source / "build" / "tier0" / "libtier0.dylib", f"{source}/build/tier0/libtier0.dylib")
    vstdlib = build_library(output / "bin" / "libvstdlib.dylib", "@rpath/libvstdlib.dylib", zlib)
    shutil.copy2(tier0, output / "bin" / "libtier0.dylib")
    build_library(output / "bin" / "libengine.dylib", f"{source}/build/engine/libengine.dylib", tier0, vstdlib, zlib)
    build_library(output / "hl2" / "bin" / "libclient.dylib", f"{source}/build/client/libclient.dylib", tier0, zlib)
    write_file(output / "steam_launcher", LAUNCHER)
    game = make_game("Half-Life 2", "hl2")
    valve = build_library(game.path / "bin" / "libvalve.dylib", "/Valve/libvalve.dylib", zlib)
    valve_bytes = valve.read_bytes()

    install_source(step_context, game)

    bin_dir = game.path / "bin"
    assert links(bin_dir / "libengine.dylib") == [
        "@loader_path/libengine.dylib", "@loader_path/libtier0.dylib", "@rpath/libvstdlib.dylib",
        "@loader_path/libz.1.dylib"]
    assert links(bin_dir / "libvstdlib.dylib") == ["@rpath/libvstdlib.dylib", "@loader_path/libz.1.dylib"]
    assert links(bin_dir / "libtier0.dylib") == ["@loader_path/libtier0.dylib"]
    assert links(bin_dir / "libz.1.dylib") == ["@loader_path/libz.1.dylib"]
    assert links(game.path / "hl2" / "bin" / "libclient.dylib") == [
        "@loader_path/libclient.dylib", "@loader_path/../../bin/libtier0.dylib", "@loader_path/../../bin/libz.1.dylib"]
    assert valve.read_bytes() == valve_bytes


def test_source_installer_installs_the_steam_launcher_as_the_windows_executable_too(step_context, make_game,
                                                                                    source_dir, mock_run_command):
    game = make_game("Day of Defeat Source", "dod")
    write_file(game.path / "hl2.sh", VALVE_SCRIPT)
    write_file(game.path / "old_launcher", b"old")
    (game.path / "dod.exe").symlink_to("old_launcher")

    install_source(step_context, game, steam_executable="dod.exe")

    steam_exe = game.path / "dod.exe"
    assert not steam_exe.is_symlink()
    assert steam_exe.read_bytes() == (game.path / "hl2.sh").read_bytes() == LAUNCHER
    assert steam_exe.stat().st_mode & 0o777 == 0o755
    assert (game.path / "old_launcher").read_bytes() == b"old"
    assert (game.path / "hl2_launcher.sh").read_bytes() == VALVE_SCRIPT


def test_source_installer_keeps_valves_script_and_puts_the_steam_launcher_in_its_place(step_context, make_game,
                                                                                       source_dir, mock_run_command):
    game = make_game("Half-Life 2", "hl2")
    write_file(game.path / "hl2.sh", VALVE_SCRIPT)

    install_source(step_context, game)

    assert (game.path / "hl2_launcher.sh").read_bytes() == VALVE_SCRIPT
    assert (game.path / "hl2.sh").read_bytes() == LAUNCHER
    assert (game.path / "hl2.sh").stat().st_mode & 0o777 == 0o755
    assert not (game.path / "hl2mp.exe").exists()


@pytest.mark.parametrize(("hl2_sh", "kept_script"), [
    (LAUNCHER, VALVE_SCRIPT),
    (VALVE_SCRIPT.replace(b"exec", b"exec -a hl2"), VALVE_SCRIPT.replace(b"exec", b"exec -a hl2")),
], ids=["patched-before", "restored-by-steam"])
def test_source_installer_patching_again_keeps_the_newest_valve_script(step_context, make_game, source_dir,
                                                                       mock_run_command, hl2_sh, kept_script):
    game = make_game("Half-Life 2", "lostcoast")
    write_file(game.path / "hl2.sh", hl2_sh)
    write_file(game.path / "hl2_launcher.sh", VALVE_SCRIPT)

    install_source(step_context, game)

    assert (game.path / "hl2_launcher.sh").read_bytes() == kept_script
    assert (game.path / "hl2.sh").read_bytes() == LAUNCHER


def test_source_installer_installs_the_steam_launcher_even_without_valves_script(step_context, make_game,
                                                                                 source_dir, mock_run_command):
    game = make_game("Portal", "portal")

    install_source(step_context, game)

    assert (game.path / "hl2.sh").read_bytes() == LAUNCHER
    assert not (game.path / "hl2_launcher.sh").exists()


@pytest.mark.parametrize("steam_executable", ["", "dod.exe"], ids=["single-player", "multiplayer"])
def test_source_installer_needs_the_steam_launcher(step_context, make_game, source_dir, mock_run_command,
                                                   steam_executable):
    game = make_game("Day of Defeat Source", "dod")
    write_file(game.path / "hl2.sh", VALVE_SCRIPT)
    write_file(source_dir / "output" / "bin" / "libtier0.dylib")
    (source_dir / "output" / "steam_launcher").unlink()

    with pytest.raises(FileNotFoundError, match="Steam launcher not found"):
        install_source(step_context, game, steam_executable=steam_executable)

    assert not (game.path / "bin").exists()
    assert (game.path / "hl2.sh").read_bytes() == VALVE_SCRIPT
