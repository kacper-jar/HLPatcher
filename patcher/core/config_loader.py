import json
from pathlib import Path
from typing import Any

from patcher.core.models import EngineType, GameConfig

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"


def load_components_config() -> dict[str, dict[str, Any]]:
    return {path.stem: {**json.loads(path.read_text(encoding="utf-8")), "id": path.stem}
            for path in (DATA_DIR / "components").iterdir() if path.suffix == ".json"}


def load_games_config() -> list[GameConfig]:
    return [
        GameConfig(**{**data, "engine_type": EngineType(data["engine_type"])})
        for data in _load_data_file("games.json")
    ]


def _load_data_file(file_name: str) -> list[dict[str, Any]]:
    with open(DATA_DIR / file_name) as f:
        return json.load(f)
