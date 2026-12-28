import json
import logging
import os
import sys
from pathlib import Path

import certifi

from patcher.core import AppConfig, CommandExecutor, Component, EngineType, Game, Patch, Patcher, PatchMode, \
    PatchSettings, PatchStatus
from patcher.core.command_executor import OUTPUT_LOGGER
from patcher.core.config_loader import DATA_DIR, load_components_config
from patcher.core.pipeline import parse_step_config

BUILDS_DIR = Path("/tmp/HLPatcher-builds")
INSTALL_STEPS = {
    "generic-installer",
    "goldsrc-engine-installer",
    "source-installer",
    "archive-installer",
    "vpk-extractor"
}


def find_inputs(component_id, patch_id):
    patch_file = f"patches/{component_id}/{patch_id}.json"
    inputs = [f"data/{patch_file}"]
    for step in json.loads((DATA_DIR / patch_file).read_text(encoding="utf-8"))["steps"]:
        if "macro" in step:
            inputs.append(f"data/macros/{step['macro']}.json")
        elif step["type"] == "patch":
            inputs.append(f"data/fixes/src/{step.get('patch_container') or step['patch_dir_name'] + '-base'}/")
    return tuple(inputs)


def collect_builds(changed_files):
    builds = {}
    for component_id, config in sorted(load_components_config().items()):
        for patch in config["patches"]:
            inputs = find_inputs(component_id, patch["id"])
            if changed_files and not any(path.startswith(inputs) for path in changed_files):
                continue
            name = f"{config['name']} ({patch['name']})"
            steps = [parse_step_config(step) for step in patch["steps"] if step["type"] not in INSTALL_STEPS]
            source = next(step for step in steps if step.type == "git-fetcher")
            group = builds.setdefault((source.patch_dir_name, source.stable_commit), [])
            twin = next((other for other in group if other.patch.steps == steps), None)
            if twin:
                print(f"Skipping {name}: same build as {twin.name}")
                continue
            group.append(Component(name, config["subfolder"], EngineType.SOURCE, PatchStatus.NEEDS_PATCH,
                                   [Patch(patch["id"], patch["name"], [], steps)], id=component_id))
    return builds


def build(components, commit):
    failures = []
    while components:
        settings = PatchSettings(working_dir=BUILDS_DIR / components[0].id, script_dir=DATA_DIR.parent,
                                 patch_mode=PatchMode.STABLE)
        patcher = Patcher(settings, AppConfig(python_bin=Path(sys.executable)), [],
                          component_callback=lambda comp: print(f"\n=> Building {comp.name} at {commit}", flush=True))
        game = Game("build check", BUILDS_DIR / "game", EngineType.SOURCE, components)
        for component in components:
            (game.path / component.subfolder).mkdir(parents=True, exist_ok=True)
        try:
            patcher.run([game])
            break
        except Exception as error:
            if not patcher.timeline:
                raise
            failed = patcher.timeline[-1].component
            print("\n".join(patcher.executor.recent_output))
            failures.append(f"{failed.name} at {commit}: {str(error).splitlines()[0]}")
            components = components[components.index(failed) + 1:]
    return failures


def main(changed_files):
    BUILDS_DIR.mkdir(exist_ok=True)
    console = logging.StreamHandler(sys.stdout)
    console.addFilter(lambda record: record.name != OUTPUT_LOGGER)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S",
                        handlers=[console, logging.FileHandler(BUILDS_DIR / "build.log", "w")])
    os.environ["SSL_CERT_FILE"] = certifi.where()
    CommandExecutor.end_running_commands_on_exit()

    builds = collect_builds(changed_files)
    print("Games to build:", ", ".join(c.name for components in builds.values() for c in components) or "none")
    failures = [failure for (_, commit), components in builds.items() for failure in build(components, commit)]
    for failure in failures:
        print(f"::error title=Build failed::{failure}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
