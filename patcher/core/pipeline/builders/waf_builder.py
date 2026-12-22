import logging

from patcher.core.models import BuildStepConfig, Component, Game
from patcher.core.pipeline.base import BaseStep
from patcher.core.pipeline.registry import step

logger = logging.getLogger(__name__)


@step("waf-builder", config=BuildStepConfig)
class WafBuilder(BaseStep):
    def execute(self, game: Game, comp: Component, step_config: BuildStepConfig):
        target_dir_name = step_config.patch_dir_name
        logger.info(f"Building {target_dir_name}...")
        mod_dir = self.context.working_dir / target_dir_name
        output_dir = mod_dir / "output"

        args = []
        for arg in step_config.build_args:
            args.append(arg.format(working_dir=str(self.context.working_dir)))

        cmd = ["./waf", "configure"] + args + ["build", "install", f"--destdir={output_dir}"]
        self.context.executor.run(cmd, cwd=mod_dir)
