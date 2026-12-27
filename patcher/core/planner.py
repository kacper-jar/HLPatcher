from dataclasses import replace

from patcher.core.constants import HL2_CLASSIC, HL2_COMPLETE
from patcher.core.models import Component, EngineType, Game

SOURCE_ENGINE_BUILD_MINUTES = 7
SOURCE_ENGINE_BUILD_SPACE_MB = 1500
ANNIVERSARY_ENGINE_BUILD_SPACE_MB = 2100
BUILD_TOOLS_SPACE_MB = 150
REPLACED_BY_HL2_COMPLETE = {"half-life-2", "half-life-2-lost-coast", "half-life-2-episodic", "half-life-source"}


class Planner:
    def __init__(self, games: list[Game]):
        self._games = games
        self._components = {c.id: c for game in games for c in game.components}

    def plan(self, selected: list[Component]) -> list[Game]:
        planned_ids = self._planned_ids(selected)

        planned_games = []
        for game in self._games:
            components = sorted((c for c in game.components if c.id in planned_ids), key=lambda c: not c.auto_select)
            if components:
                planned_games.append(replace(game, components=components))
        return planned_games

    def estimate(self, selected: list[Component]) -> tuple[int, int]:
        planned = [c for game in self.plan(selected) for c in game.components]
        minutes = sum(c.patch.estimated_time for c in planned)
        space_mb = sum(c.patch.estimated_space for c in planned)

        engines = {next((s.patch_dir_name for s in c.patch.steps if s.type == "git-fetcher"), "")
                   for c in planned if c.engine_type == EngineType.SOURCE}
        minutes += SOURCE_ENGINE_BUILD_MINUTES * len(engines)
        space_mb += sum(ANNIVERSARY_ENGINE_BUILD_SPACE_MB if engine == "source-engine-anniversary"
                        else SOURCE_ENGINE_BUILD_SPACE_MB for engine in engines)
        if planned:
            space_mb += BUILD_TOOLS_SPACE_MB
        return minutes, space_mb

    def find_missing_dependencies(self, selected: list[Component]) -> list[str]:
        planned_ids = self._planned_ids(selected)

        missing = []
        for component in selected:
            for dependency_id in component.patch.depends_on:
                dependency = self._components.get(dependency_id)
                if dependency is None or (dependency.needs_patch and dependency_id not in planned_ids):
                    missing.append(dependency_id)
        return list(dict.fromkeys(missing))

    def find_components_to_downgrade(self, selected: list[Component]) -> list[tuple[Game, Component]]:
        return [(game, c) for game in self._games for c in game.components
                if c in selected and c.patch.downgrade_requires]

    def find_editions(self) -> list[Game]:
        paths = [game.path for game in self._games]
        return [game for game in self._games if paths.count(game.path) > 1]

    def must_choose_edition(self) -> bool:
        if self.is_complete_patched() and not self._hidden_by_complete():
            return False
        return bool(self.find_editions())

    def is_complete_patched(self) -> bool:
        return any(not component.needs_patch for game in self._games if game.id == HL2_COMPLETE
                   for component in game.components)

    def games_for_edition(self, edition: str) -> list[Game]:
        return self.without_game(HL2_CLASSIC if edition == HL2_COMPLETE else HL2_COMPLETE)

    def without_game(self, game_id: str) -> list[Game]:
        gone = {c.id for game in self._games if game.id == game_id for c in game.components}
        remaining = []
        for game in self._games:
            components = [c for c in game.components if not gone.intersection(c.patch.depends_on)]
            if game.id != game_id and components:
                remaining.append(replace(game, components=components))
        return remaining

    def _hidden_by_complete(self) -> set[str]:
        kept = {c.id for game in self.games_for_edition(HL2_COMPLETE) for c in game.components}
        return self._components.keys() - kept - REPLACED_BY_HL2_COMPLETE

    def _planned_ids(self, selected: list[Component]) -> set[str]:
        planned_ids = {c.id for c in selected}
        for component in selected:
            for dependency_id in component.patch.depends_on:
                dependency = self._components.get(dependency_id)
                if dependency is not None and dependency.auto_select and dependency.needs_patch:
                    planned_ids.add(dependency_id)
        return planned_ids
