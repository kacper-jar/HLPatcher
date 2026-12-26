import subprocess
import sys

from patcher.core import (ArchiveInstallStepConfig, BuildStepConfig, DmgExtractStepConfig, GitFetchStepConfig,
                          InstallStepConfig, PatchStepConfig, UrlFetchStepConfig, VpkExtractStepConfig)
from patcher.core.models import SourceInstallStepConfig
from patcher.core.pipeline import STEP_REGISTRY
from patcher.core.pipeline.builders import CMakeBuilder, WafBuilder
from patcher.core.pipeline.fetchers import GitFetcher, UrlFetcherStep
from patcher.core.pipeline.installers import (ArchiveInstallerStep, GenericInstaller, GoldSrcEngineInstaller,
                                              SourceInstaller)
from patcher.core.pipeline.misc import DmgExtractorStep, PatchStep, VpkExtractorStep

STEPS = {
    "git-fetcher": (GitFetcher, GitFetchStepConfig),
    "url-fetcher": (UrlFetcherStep, UrlFetchStepConfig),
    "cmake-builder": (CMakeBuilder, BuildStepConfig),
    "waf-builder": (WafBuilder, BuildStepConfig),
    "patch": (PatchStep, PatchStepConfig),
    "generic-installer": (GenericInstaller, InstallStepConfig),
    "goldsrc-engine-installer": (GoldSrcEngineInstaller, InstallStepConfig),
    "source-installer": (SourceInstaller, SourceInstallStepConfig),
    "archive-installer": (ArchiveInstallerStep, ArchiveInstallStepConfig),
    "vpk-extractor": (VpkExtractorStep, VpkExtractStepConfig),
    "dmg-extractor": (DmgExtractorStep, DmgExtractStepConfig),
}


def test_every_step_type_is_registered_with_its_config():
    assert {name: (step_class, step_class.config_class) for name, step_class in STEP_REGISTRY.items()} == STEPS


def test_importing_the_pipeline_registers_every_step(pytestconfig):
    result = subprocess.run(
        [sys.executable, "-c", "from patcher.core.pipeline import STEP_REGISTRY; print(*STEP_REGISTRY)"],
        cwd=pytestconfig.rootpath, capture_output=True, text=True, check=True,
    )

    assert sorted(result.stdout.split()) == sorted(STEPS)


def test_steps_that_write_to_the_game_cannot_be_interrupted():
    assert {name for name, step_class in STEP_REGISTRY.items() if not step_class.interruptible} == {
        "generic-installer", "goldsrc-engine-installer", "source-installer", "archive-installer", "vpk-extractor",
    }
