import errno
import logging
import os
import shutil
import subprocess
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from patcher.core.command_executor import CommandExecutor
from patcher.core.models import AppConfig, Component, Game, PatchContext, StepContext, StepRecord
from patcher.core.pipeline import STEP_REGISTRY

logger = logging.getLogger(__name__)


class Patcher:
    def __init__(self, context: PatchContext, config: AppConfig,
                 component_callback: Callable[[Component], None] | None = None,
                 step_callback: Callable[[int, int, list[str]], None] | None = None,
                 stage_callback: Callable[[str], None] | None = None):
        self._context = context
        self._config = config
        self._component_callback = component_callback
        self._step_callback = step_callback
        self._stage_callback = stage_callback
        self.executor = CommandExecutor(self._context.working_dir, self._context.suppress_warnings)
        self.timeline: list[StepRecord] = []

    def stop(self):
        self.executor.stop()

    def _notify_component(self, component: Component):
        if self._component_callback:
            self._component_callback(component)

    def _notify_step(self, current: int, total: int, tags: list[str]):
        if self._step_callback:
            self._step_callback(current, total, tags)

    def _notify_stage(self, stage: str):
        if self._stage_callback:
            self._stage_callback(stage)

    def count_components(self, selected_games: list[Game]) -> int:
        return sum(1 for g in selected_games for c in g.components if c.needs_patch)

    def create_step_context(self) -> StepContext:
        return StepContext(
            working_dir=self._context.working_dir,
            script_dir=self._context.script_dir,
            steam_library_path=self._context.steam_library_path,
            patch_mode=self._context.patch_mode,
            executor=self.executor,
        )

    def run(self, selected_games: list[Game]):
        caffeinate = subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
        try:
            self._patch(selected_games)
        finally:
            caffeinate.terminate()
            caffeinate.wait()

    def _patch(self, selected_games: list[Game]):
        self._create_backup(selected_games)
        self._prepare_environment()

        step_context = self.create_step_context()
        for game in selected_games:
            for comp in game.components:
                if not comp.needs_patch:
                    continue

                self._notify_component(comp)

                for i, step_config in enumerate(comp.steps):
                    self.executor.raise_if_stopped()
                    self._notify_step(i + 1, len(comp.steps), step_config.tags)
                    step_type = step_config.type
                    step_class = STEP_REGISTRY.get(step_type)
                    if not step_class:
                        raise ValueError(f"Unknown step type: {step_type}")

                    step = step_class(step_context)
                    self.executor.interruptible = step.interruptible
                    record = StepRecord(game, comp, i + 1, len(comp.steps), step_config, datetime.now())
                    self.timeline.append(record)
                    step.execute(game, comp, step_config)
                    record.finished = datetime.now()

        self._cleanup()

    def _create_backup(self, selected_games: list[Game]):
        if not self._context.create_backup:
            logger.info("Skipping backups")
            return

        games_to_backup = [g for g in selected_games if g.needs_patch]
        if not games_to_backup:
            return

        self._notify_stage("backup")
        logger.info("Creating backups...")
        date_str = datetime.now().strftime("%Y-%m-%d")
        for game in games_to_backup:
            self.executor.raise_if_stopped()
            folder = Path.home() / "Documents" / f"{game.name} backup ({date_str})"
            archive = folder.with_name(f"{folder.name}.zip")
            existing = next((path for path in (folder, archive) if path.exists()), None)
            if existing:
                logger.info(f"Keeping the existing backup at {existing}")
                continue

            backup_dest = archive if self._context.compress_backup else folder
            incomplete_dest = backup_dest.with_name(f"{folder.name} (incomplete){backup_dest.suffix}")
            shutil.rmtree(incomplete_dest, ignore_errors=True)
            backup_dest.parent.mkdir(parents=True, exist_ok=True)
            required = sum(
                (Path(root) / name).stat().st_size
                for root, _, files in os.walk(game.path, followlinks=True)
                for name in files
            )
            free = shutil.disk_usage(backup_dest.parent).free
            if free < required:
                raise OSError(
                    errno.ENOSPC,
                    f"Not enough disk space to back up {game.name} "
                    f"({required:,} bytes required, {free:,} bytes available)",
                    str(backup_dest),
                )
            logger.info(f"Backing up {game.path} to {backup_dest}")
            if self._context.compress_backup:
                self.executor.run(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", str(game.path),
                                   str(incomplete_dest)])
            else:
                shutil.copytree(game.path, incomplete_dest)
            incomplete_dest.rename(backup_dest)
        logger.info("Backups complete")

    def _prepare_environment(self):
        self._notify_stage("prepare")
        logger.info("Preparing environment...")
        self._remove_working_dir()
        self._context.working_dir.mkdir(parents=True)

        python_bin = str(self._config.python_bin) if self._config.python_bin else "python3"
        logger.info("Setting up Python venv for build tools...")
        self.executor.run([python_bin, "-m", "venv", str(self.executor.venv_dir)])
        venv_pip = str(self.executor.venv_dir / "bin" / "pip")
        requirements = self._context.script_dir / "requirements-buildvenv.txt"
        self.executor.run([venv_pip, "install", "-r", str(requirements)])

    def _cleanup(self):
        if self._context.keep_working_dir:
            logger.info("Keeping the working folder")
            return
        logger.info("Cleaning up...")
        self._remove_working_dir()

    def _remove_working_dir(self):
        if self._context.working_dir.exists():
            shutil.rmtree(self._context.working_dir)
