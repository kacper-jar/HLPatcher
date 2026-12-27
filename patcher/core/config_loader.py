import json
import logging
from pathlib import Path
from typing import Any

from patcher.core.models import EngineType, GameConfig

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"

logger = logging.getLogger(__name__)


def load_components_config() -> dict[str, dict[str, Any]]:
    components = {}
    for path in (DATA_DIR / "components").iterdir():
        if path.suffix == ".json":
            component = _load_data_file(f"components/{path.name}")
            patches = [_load_patch(path.stem, patch_id) for patch_id in component["patches"]]
            components[path.stem] = {**component, "id": path.stem, "patches": patches}
            logger.info(f"Loaded component configuration for '{path.stem}'")
    return components


def load_games_config() -> list[GameConfig]:
    games = [
        GameConfig(**{**data, "engine_type": EngineType(data["engine_type"])})
        for data in _load_data_file("games.json")
    ]
    logger.info("Loaded game configuration from 'games.json'")
    return games


def _load_patch(component_id: str, patch_id: str) -> dict[str, Any]:
    patch = _load_data_file(f"patches/{component_id}/{patch_id}.json")
    return {**patch, "id": patch_id, "steps": _expand_macros(patch["steps"])}


def _load_data_file(file_name: str) -> Any:
    with open(DATA_DIR / file_name, encoding="utf-8") as f:
        return json.load(f)


def _expand_macros(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    expanded = []
    for step in steps:
        if "macro" in step:
            fields = {key: value for key, value in step.items() if key != "macro"}
            macro = _load_data_file(f"macros/{step['macro']}.json")
            expanded += [{**macro_step, **fields} for macro_step in macro]
        else:
            expanded.append(step)
    return expanded
