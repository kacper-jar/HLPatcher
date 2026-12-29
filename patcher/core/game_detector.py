import logging
from pathlib import Path

from patcher.core.config_loader import load_components_config, load_games_config
from patcher.core.models import Component, EngineType, Game, GameConfig, Patch, PatchStatus, Requirements
from patcher.core.pipeline import parse_step_config

logger = logging.getLogger(__name__)


class GameDetector:
    def __init__(self, games_folders: list[Path]):
        self._games_folders = games_folders
        self._games_config = load_games_config()
        self._components_config = load_components_config()
        self._validate_config()
        self._patches = {c["id"]: [self._parse_patch(c, patch) for patch in c["patches"]]
                         for c in self._components_config.values()}
        self._validate_requirements()

    def _validate_config(self):
        listed = [component_id for g in self._games_config for component_id in g.components]
        unknown = [i for i in listed if i not in self._components_config]
        if unknown:
            raise ValueError(f"Unknown components listed by games: {', '.join(unknown)}")

        duplicates = sorted({i for i in listed if listed.count(i) > 1})
        if duplicates:
            raise ValueError(f"Components listed more than once: {', '.join(duplicates)}")

    def _validate_requirements(self):
        known = {component_id: {patch.id for patch in patches} for component_id, patches in self._patches.items()}
        broken = [f"{component_id}/{patch.id}" for component_id, patches in self._patches.items() for patch in patches
                  if patch.requires.components - known.keys()
                  or any(set(ids) - known[i] for i, ids in patch.requires.patched.items())]
        if broken:
            raise ValueError(f"Patches requiring unknown components or patches: {', '.join(broken)}")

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
                patched = launcher_patched and any(self._has_patched_files(component_path, patch.patched_files)
                                                   for patch in self._patches[comp_def["id"]])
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
            if unpatched.intersection(component.patch.requires.patched):
                component.status = PatchStatus.NEEDS_PATCH

    def _create_component(self, comp_def: dict, engine_type: EngineType, patched: bool) -> Component:
        return Component(
            id=comp_def["id"],
            name=comp_def["name"],
            subfolder=comp_def["subfolder"],
            engine_type=engine_type,
            status=PatchStatus.ALREADY_PATCHED if patched else PatchStatus.NEEDS_PATCH,
            patches=self._patches[comp_def["id"]],
            auto_select=comp_def.get("auto_select", False),
            steam_app_id=comp_def.get("steam_app_id", 0),
        )

    @staticmethod
    def _parse_patch(comp_def: dict, patch_def: dict) -> Patch:
        try:
            return Patch(**{**patch_def, "requires": Requirements(**patch_def.get("requires", {})),
                            "steps": [parse_step_config(step_def) for step_def in patch_def["steps"]]})
        except (TypeError, ValueError) as e:
            raise ValueError(f"Invalid patch {patch_def['id']} in {comp_def['name']}: {e}") from e
