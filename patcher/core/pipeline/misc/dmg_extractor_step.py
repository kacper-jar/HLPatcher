import logging
import shutil
import tempfile
from pathlib import Path

from patcher.core.models import Component, DmgExtractStepConfig, Game
from patcher.core.pipeline.base import BaseStep
from patcher.core.pipeline.registry import step

logger = logging.getLogger(__name__)


@step("dmg-extractor", config=DmgExtractStepConfig)
class DmgExtractorStep(BaseStep):
    def execute(self, game: Game, comp: Component, step_config: DmgExtractStepConfig):
        patch_dir = self.context.working_dir / step_config.patch_dir_name
        image = patch_dir / step_config.image
        destination = patch_dir / step_config.output_dir / Path(step_config.folder).name
        executor = self.context.executor

        if destination.is_dir():
            logger.info(f"{destination.name} already exists in {step_config.patch_dir_name}. Skipping.")
            return
        if not image.is_file():
            raise FileNotFoundError(f"Disk image not found: {image}")

        with tempfile.TemporaryDirectory(dir=patch_dir) as temp_dir:
            staged = Path(temp_dir) / destination.name
            with tempfile.TemporaryDirectory(prefix="HLPatcher-", ignore_cleanup_errors=True) as mount_point:
                logger.info(f"Copying {step_config.folder} out of {image.name}")
                executor.run(["hdiutil", "attach", str(image), "-nobrowse", "-readonly", "-mountpoint", mount_point])
                try:
                    shutil.copytree(Path(mount_point) / step_config.folder, staged)
                finally:
                    interruptible = executor.interruptible
                    executor.interruptible = False
                    try:
                        executor.run(["hdiutil", "detach", mount_point])
                    finally:
                        executor.interruptible = interruptible

            executor.raise_if_stopped()
            destination.parent.mkdir(parents=True, exist_ok=True)
            staged.replace(destination)
