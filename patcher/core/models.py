from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import NamedTuple

from patcher.core.command_executor import CommandExecutor


class EngineType(Enum):
    GOLDSRC = "GoldSrc"
    SOURCE = "Source"


class PatchMode(Enum):
    LATEST = "Latest"
    STABLE = "Stable"


@dataclass
class AppConfig:
    debug: bool = False
    python_bin: Path | None = None


class PatchStatus(Enum):
    NEEDS_PATCH = "Needs patching"
    ALREADY_PATCHED = "Already patched"


@dataclass
class StepConfig:
    type: str
    tags: list[str] = field(default_factory=list)


@dataclass
class GitFetchStepConfig(StepConfig):
    url: str = ""
    patch_dir_name: str = ""
    branch: str = ""
    stable_commit: str = ""
    force_stable: bool = False
    skip_submodules: list[str] = field(default_factory=list)


@dataclass
class UrlFetchStepConfig(StepConfig):
    url: str = ""
    mirrors: list[str] = field(default_factory=list)
    patch_dir_name: str = ""
    destination: str = "archive.tmp"
    sha256: str = ""


@dataclass
class PatchStepConfig(StepConfig):
    patch_dir_name: str = ""
    patch_container: str = ""


@dataclass
class BuildStepConfig(StepConfig):
    patch_dir_name: str = ""
    build_args: list[str] = field(default_factory=list)


@dataclass
class InstallStepConfig(StepConfig):
    patch_dir_name: str = ""


@dataclass
class VpkExtractStepConfig(StepConfig):
    vpk_path: str = ""
    files: list[str] = field(default_factory=list)
    output_dir: str = ""


@dataclass
class DmgExtractStepConfig(StepConfig):
    patch_dir_name: str = ""
    image: str = ""
    folder: str = ""
    output_dir: str = ""


@dataclass
class ArchiveInstallStepConfig(InstallStepConfig):
    output_dir: str = ""
    file_pattern: str = ""


@dataclass
class SourceInstallStepConfig(InstallStepConfig):
    steam_executable: str = ""
    install_from: str = ""
    extra_folders: list[str] = field(default_factory=list)


@dataclass
class Requirements:
    installed: list[str] = field(default_factory=list)
    patched: dict[str, list[str]] = field(default_factory=dict)
    downgraded: dict[str, dict[str, str]] = field(default_factory=dict)

    @property
    def components(self) -> set[str]:
        return {*self.installed, *self.patched, *self.downgraded}


@dataclass
class Patch:
    id: str
    name: str
    patched_files: list[str]
    steps: list[StepConfig]
    requires: Requirements = field(default_factory=Requirements)
    downgrade_group: str = ""
    estimated_time: int = 0
    estimated_space: int = 0


@dataclass
class Component:
    name: str
    subfolder: str
    engine_type: EngineType
    status: PatchStatus
    patches: list[Patch]
    id: str = ""
    auto_select: bool = False
    steam_app_id: int = 0
    patch: Patch = field(init=False)

    def __post_init__(self):
        self.patch = self.patches[0]

    @property
    def needs_patch(self) -> bool:
        return self.status == PatchStatus.NEEDS_PATCH


@dataclass
class GameConfig:
    id: str
    folder: str
    install_marker: str
    launcher: str
    engine_type: EngineType
    components: list[str]
    fallback_marker: str = ""


@dataclass
class Game:
    name: str
    path: Path
    engine_type: EngineType
    components: list[Component] = field(default_factory=list)
    id: str = ""

    @property
    def needs_patch(self) -> bool:
        return any(c.needs_patch for c in self.components)

    @property
    def all_patched(self) -> bool:
        return all(not c.needs_patch for c in self.components)


@dataclass
class Downgrade:
    game: Game
    component: Component
    guide: str
    files: dict[str, str]


@dataclass
class PatchSettings:
    working_dir: Path
    script_dir: Path
    patch_mode: PatchMode = PatchMode.LATEST
    create_backup: bool = False
    compress_backup: bool = False
    suppress_warnings: bool = True
    keep_working_dir: bool = False


@dataclass
class PatchContext:
    games_folders: list[Path] = field(default_factory=list)
    detected_games: list[Game] = field(default_factory=list)
    games: list[Game] = field(default_factory=list)
    selected_components: list[Component] = field(default_factory=list)
    patching_error: str = ""
    failure_report: Path | None = None


@dataclass
class StepContext:
    working_dir: Path
    script_dir: Path
    game_paths: dict[str, Path]
    patch_mode: PatchMode
    executor: CommandExecutor
    applied_patch_containers: set[tuple[str, str]] = field(default_factory=set)


@dataclass
class StepRecord:
    game: Game
    component: Component
    number: int
    total: int
    config: StepConfig
    started: datetime
    finished: datetime | None = None


@dataclass
class UpdateInfo:
    latest_version: str
    update_available: bool
    release_url: str


class VpkEntry(NamedTuple):
    crc: int
    archive_index: int
    offset: int
    length: int
    preload: bytes


@dataclass
class GuideStepConfig:
    step_title: str
    step_description: str
    step_command: str = ""
    step_button_text: str = ""
    step_button_url: str = ""


@dataclass
class GuideConfig:
    title: str
    steps: list[GuideStepConfig] = field(default_factory=list)
