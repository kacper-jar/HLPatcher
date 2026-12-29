from dataclasses import replace

from patcher.core.constants import HL2_CLASSIC, HL2_COMPLETE
from patcher.core.models import Component, Downgrade, EngineType, Game, Patch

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
        planned_ids = self._planned_ids(self.patchable(selected))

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

    def patchable(self, selected: list[Component]) -> list[Component]:
        return [component for component in selected if self.usable_patches(component, selected)]

    def usable_patches(self, component: Component, selected: list[Component]) -> list[Patch]:
        return [patch for patch in component.patches if not self.unmet_requirements(patch, selected)]

    def unmet_requirements(self, patch: Patch, selected: list[Component]) -> list[str]:
        requires = patch.requires
        ready = {c.id: c.patch.id for c in self._components.values()
                 if c in selected or c.auto_select or not c.needs_patch}
        return [*(i for i in (*requires.installed, *requires.downgraded) if i not in self._components),
                *(i for i, patches in requires.patched.items() if ready.get(i) not in patches)]

    def find_downgrades(self, selected: list[Component]) -> list[Downgrade]:
        patches = [component.patch for component in self.patchable(selected)]
        downgrades = []
        for game in self._games:
            for component in game.components:
                needing = [patch for patch in patches if component.id in patch.requires.downgraded]
                if needing:
                    files = {path: digest for patch in needing
                             for path, digest in patch.requires.downgraded[component.id].items()}
                    guide = needing[0].downgrade_group or component.subfolder
                    downgrades.append(Downgrade(game, component, guide, files))
        return downgrades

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
            components = [c for c in game.components
                          if any(gone.isdisjoint(patch.requires.components) for patch in c.patches)]
            if game.id != game_id and components:
                remaining.append(replace(game, components=components))
        return remaining

    def _hidden_by_complete(self) -> set[str]:
        kept = {c.id for game in self.games_for_edition(HL2_COMPLETE) for c in game.components}
        return self._components.keys() - kept - REPLACED_BY_HL2_COMPLETE

    def _planned_ids(self, selected: list[Component]) -> set[str]:
        planned_ids = {c.id for c in selected}
        for component in selected:
            for dependency_id in component.patch.requires.patched:
                dependency = self._components.get(dependency_id)
                if dependency is not None and dependency.auto_select and dependency.needs_patch:
                    planned_ids.add(dependency_id)
        return planned_ids
