import logging
import shutil
from pathlib import Path

from patcher.core.models import Component, Game, SourceInstallStepConfig
from patcher.core.pipeline.base import BaseStep
from patcher.core.pipeline.registry import step

logger = logging.getLogger(__name__)

LINK_COMMANDS = {"LC_LOAD_DYLIB", "LC_LOAD_WEAK_DYLIB", "LC_REEXPORT_DYLIB"}


@step("source-installer", config=SourceInstallStepConfig)
class SourceInstaller(BaseStep):
    interruptible = False

    def execute(self, game: Game, comp: Component, step_config: SourceInstallStepConfig):
        subfolder = comp.subfolder
        logger.info(f"Installing to {game.name}...")

        source_dir = self.context.working_dir / step_config.patch_dir_name
        output_dir = source_dir / "output"

        steam_launcher = output_dir / "steam_launcher"
        if not steam_launcher.is_file():
            raise FileNotFoundError(f"Steam launcher not found: {steam_launcher}")

        folders = [("bin", "bin"), (step_config.install_from or subfolder, subfolder),
                   *((folder, folder) for folder in step_config.extra_folders)]
        for source, destination in folders:
            if (output_dir / source).is_dir():
                shutil.copytree(output_dir / source, game.path / destination, dirs_exist_ok=True)

        thirdparty_libs = source_dir / "thirdparty" / "install" / "lib"
        bin_dir = game.path / "bin"
        bin_dir.mkdir(exist_ok=True)
        for dylib in thirdparty_libs.glob("*.dylib"):
            shutil.copy2(dylib, bin_dir / dylib.name)

        hl2_launcher = output_dir / "hl2_launcher"
        if hl2_launcher.exists():
            self._swap_in_copy(hl2_launcher, game.path / "hl2_osx")

        valve_script = game.path / "hl2.sh"
        if valve_script.is_file() and valve_script.read_bytes().startswith(b"#!"):
            logger.info("Keeping Valve's hl2.sh as hl2_launcher.sh...")
            shutil.copy2(valve_script, game.path / "hl2_launcher.sh")
        self._install_steam_launcher(steam_launcher, game.path / "hl2.sh")
        if step_config.steam_executable:
            self._install_steam_launcher(steam_launcher, game.path / step_config.steam_executable)

        self._fix_links(game.path, output_dir, folders, thirdparty_libs)

    def _install_steam_launcher(self, steam_launcher: Path, destination: Path):
        logger.info(f"Installing Steam launcher as {destination.name}...")
        self._swap_in_copy(steam_launcher, destination)

    @staticmethod
    def _swap_in_copy(source: Path, destination: Path):
        staged = destination.with_name(f"{destination.name}.hlpatcher-new")
        try:
            shutil.copy2(source, staged)
        except OSError:
            staged.unlink(missing_ok=True)
            raise
        staged.chmod(0o755)
        staged.replace(destination)

    def _fix_links(self, game_path: Path, output_dir: Path, folders: list[tuple[str, str]], thirdparty_libs: Path):
        logger.info("Fixing Source Engine links...")
        bin_dir = game_path / "bin"
        libraries = [bin_dir / dylib.name for dylib in sorted(thirdparty_libs.glob("*.dylib"))]
        for source, destination in folders:
            libraries += [game_path / destination / library.relative_to(output_dir / source)
                          for library in sorted((output_dir / source).rglob("*.dylib"))]

        for library in libraries:
            to_bin = bin_dir.relative_to(library.parent, walk_up=True)
            prefix = "@loader_path" if to_bin == Path(".") else f"@loader_path/{to_bin}"
            own_id, links = self._read_links(library)
            args = ["-id", f"@loader_path/{library.name}"] if own_id.startswith("/") else []
            for link in links:
                if link.startswith("/") and not link.startswith(("/usr/lib/", "/System/")):
                    args += ["-change", link, f"{prefix}/{Path(link).name}"]
            if args:
                self.context.executor.run(["install_name_tool", *args, library.name], cwd=library.parent)

    def _read_links(self, library: Path) -> tuple[str, list[str]]:
        output = self.context.executor.run(["otool", "-l", library.name], cwd=library.parent, capture=True).stdout
        own_id, links, command = "", [], ""
        for line in output.splitlines():
            key, _, value = line.strip().partition(" ")
            if key == "cmd":
                command = value
            elif key == "name" and (command == "LC_ID_DYLIB" or command in LINK_COMMANDS):
                path = value.rsplit(" (offset", 1)[0]
                if command == "LC_ID_DYLIB":
                    own_id = path
                else:
                    links.append(path)
        return own_id, links
