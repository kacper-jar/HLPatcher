import logging
from pathlib import Path

from patcher.core.config_loader import load_components_config, load_games_config
from patcher.core.models import Component, EngineType, Game, GameConfig, PatchStatus, StepConfig
from patcher.core.pipeline import parse_step_config

logger = logging.getLogger(__name__)


class GameDetector:
    def __init__(self, games_folders: list[Path]):
        self._games_folders = games_folders
        self._games_config = load_games_config()
        self._components_config = load_components_config()
        self._validate_config()
        self._steps_by_component = {c["id"]: self._parse_steps(c) for c in self._components_config.values()}

    def _validate_config(self):
        listed = [component_id for g in self._games_config for component_id in g.components]
        unknown = [i for i in listed if i not in self._components_config]
        if unknown:
            raise ValueError(f"Unknown components listed by games: {', '.join(unknown)}")

        duplicates = sorted({i for i in listed if listed.count(i) > 1})
        if duplicates:
            raise ValueError(f"Components listed more than once: {', '.join(duplicates)}")

        broken = [c["name"] for c in self._components_config.values()
                  if any(dep not in self._components_config for dep in c.get("depends_on", []))]
        if broken:
            raise ValueError(f"Components depending on unknown components: {', '.join(broken)}")

    def scan(self) -> list[Game]:
        found = [game for game_config in self._games_config for games_folder in self._games_folders
                 if (game := self._scan_game(games_folder, game_config))]

        games = []
        for game in found:
            used = max((copy for copy in found if copy.path.name == game.path.name), key=self._is_installed_by_steam)
            if game.path == used.path:
                games.append(game)
            else:
                logger.info(f"Ignoring {game.path}, using the copy at {used.path}")
        return games

    @staticmethod
    def _is_installed_by_steam(game: Game) -> bool:
        steamapps = game.path.parent.parent
        return any((steamapps / f"appmanifest_{component.steam_app_id}.acf").is_file() for component in game.components)

    def _scan_game(self, games_folder: Path, game_config: GameConfig) -> Game | None:
        folder_name = game_config.folder
        install_marker = game_config.install_marker
        fallback_marker = game_config.fallback_marker
        component_defs = [self._components_config[component_id] for component_id in game_config.components]

        game_path = games_folder / folder_name
        if not game_path.is_dir():
            logger.info(f"{folder_name} folder not found at {game_path}")
            return None

        if not (game_path / install_marker).is_file():
            if not fallback_marker:
                logger.info(f"{install_marker} not found in {game_path}")
                return None

            fallback_found = False
            for comp_def in component_defs:
                subfolder = comp_def.get("subfolder", "")
                if subfolder and (game_path / subfolder / fallback_marker).is_file():
                    fallback_found = True
                    break

            if not fallback_found:
                logger.info(f"{install_marker} and {fallback_marker} not found in {game_path}")
                return None

        engine_type = game_config.engine_type
        logger.info(f"Found {engine_type.value} installation at {game_path}")

        launcher_patched = self._is_launcher_patched(game_path / game_config.launcher)
        if not launcher_patched:
            logger.info(f"{game_config.launcher} is missing or still Valve's")

        components = []
        for comp_def in component_defs:
            component_path = game_path / comp_def["subfolder"]
            if component_path.is_dir():
                patched = launcher_patched and self._has_patched_files(component_path, comp_def["patched_files"])
                components.append(self._create_component(comp_def, engine_type, patched))

        if not components:
            return None

        self._unpatch_dependents(components)
        for component in components:
            logger.info(f"{component.name} - {component.status.value}")

        return Game(
            name=f"{engine_type.value} ({folder_name})",
            path=game_path,
            engine_type=engine_type,
            components=components,
            id=game_config.id,
        )

    @staticmethod
    def _is_launcher_patched(launcher: Path) -> bool:
        return launcher.is_file() and not launcher.read_bytes().startswith(b"#!")

    @staticmethod
    def _has_patched_files(component_path: Path, patterns: list[str]) -> bool:
        return all(any(component_path.glob(pattern)) for pattern in patterns)

    @staticmethod
    def _unpatch_dependents(components: list[Component]):
        unpatched = {c.id for c in components if c.auto_select and c.needs_patch}
        for component in components:
            if unpatched.intersection(component.depends_on):
                component.status = PatchStatus.NEEDS_PATCH

    def _create_component(self, comp_def: dict, engine_type: EngineType, patched: bool) -> Component:
        return Component(
            id=comp_def["id"],
            name=comp_def["name"],
            subfolder=comp_def["subfolder"],
            engine_type=engine_type,
            status=PatchStatus.ALREADY_PATCHED if patched else PatchStatus.NEEDS_PATCH,
            downgrade_group=comp_def.get("downgrade_group", ""),
            steps=list(self._steps_by_component[comp_def["id"]]),
            downgrade_requires=comp_def.get("downgrade_requires", {}),
            depends_on=comp_def.get("depends_on", []),
            auto_select=comp_def.get("auto_select", False),
            steam_app_id=comp_def.get("steam_app_id", 0),
            estimated_patch_time=comp_def.get("estimated_time", 0),
            estimated_free_space_required=comp_def.get("estimated_space", 0),
        )

    def _parse_steps(self, comp_def: dict) -> list[StepConfig]:
        try:
            return [parse_step_config(step_def) for step_def in comp_def.get("steps", [])]
        except (TypeError, ValueError) as e:
            raise ValueError(f"Invalid step in {comp_def['name']}: {e}") from e
