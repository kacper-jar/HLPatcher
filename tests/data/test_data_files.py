import json
import re
import string

import pytest

from patcher.core import GameDetector
from patcher.core.config_loader import load_components_config
from patcher.ui.pages.progress_page import TAG_CARDS

COMPONENT_FIELDS = {"name", "subfolder", "patches", "auto_select", "steam_app_id"}
GUIDE_FIELDS = {"title", "steps"}
GUIDE_STEP_FIELDS = {"step_title", "step_description", "step_command", "step_button_text", "step_button_url"}
WAF_PLACEHOLDERS = {"working_dir"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def placeholders(text):
    return {field for _, field, _, _ in string.Formatter().parse(text) if field is not None}


def required_components(patch):
    return [comp_id for listed in patch.get("requires", {}).values() for comp_id in listed]


def downgraded(patch):
    return patch.get("requires", {}).get("downgraded", {})


def build_deps_archives(patch_folder):
    folder, archives, file = None, {}, None
    for patch in sorted(patch_folder.glob("*.patch")):
        for line in patch.read_text(encoding="utf-8").splitlines():
            if line.startswith("+++ "):
                file = line.split()[1].rsplit("/", 1)[-1]
            elif file != "build_deps.py":
                continue
            elif match := re.fullmatch(r"\+THIRDPARTY_DIR = os\.path\.abspath\('([^']+)'\)", line):
                folder = match[1]
            elif match := re.fullmatch(r"\+\s+'(\w+)': '([^']+)',?", line):
                archives[match[1]] = match[2]
    return sorted(f"{folder}/downloads/{archive}" for archive in archives.values())


@pytest.fixture(scope="module")
def data_dir(pytestconfig):
    return pytestconfig.rootpath / "data"


@pytest.fixture(scope="module")
def games(data_dir):
    return read(data_dir / "games.json")


@pytest.fixture(scope="module")
def component_files(data_dir):
    return {path.stem: read(path) for path in sorted((data_dir / "components").glob("*.json"))}


@pytest.fixture(scope="module")
def patch_files(data_dir):
    folder = data_dir / "patches"
    return {str(path.relative_to(folder).with_suffix("")): read(path) for path in sorted(folder.rglob("*.json"))}


@pytest.fixture(scope="module")
def components(games):
    loaded = load_components_config()
    return [{**loaded[comp_id], "game": game["id"]} for game in games for comp_id in game["components"]]


@pytest.fixture(scope="module")
def patches(components):
    return [{**patch, "id": f"{comp['id']}/{patch['id']}", "component": comp["id"], "game": comp["game"],
             "subfolder": comp["subfolder"]} for comp in components for patch in comp["patches"]]


@pytest.fixture(scope="module")
def games_by_guide(components, patches):
    listed = {comp["id"]: comp for comp in components}
    found = {}
    for patch in patches:
        for comp_id in downgraded(patch):
            guide = patch.get("downgrade_group") or listed[comp_id]["subfolder"]
            found.setdefault(guide, set()).add(listed[comp_id]["game"])
    return found


@pytest.fixture(scope="module")
def steps(patches):
    return [(patch["id"], step) for patch in patches for step in patch["steps"]]


@pytest.fixture(scope="module")
def guides(data_dir):
    return {path.stem: read(path) for path in sorted((data_dir / "guides").glob("*.json"))}


@pytest.fixture(scope="module")
def translations(data_dir):
    return {path.stem: read(path) for path in sorted((data_dir / "locales").glob("*.json"))}


@pytest.fixture(scope="module")
def english(translations):
    return translations["en-US"]


def test_every_game_has_its_own_id(games):
    ids = [game["id"] for game in games]

    assert sorted({game_id for game_id in ids if ids.count(game_id) > 1}) == []


def test_only_half_life_2_comes_in_two_versions(games):
    folders = [game["folder"] for game in games]
    shared = {game["id"] for game in games if folders.count(game["folder"]) > 1}

    assert shared == {"half-life-2", "half-life-2-complete"}


def test_every_game_has_components(games, components):
    assert [game["id"] for game in games if not any(comp["game"] == game["id"] for comp in components)] == []


def test_games_come_after_the_games_they_require(games, patches):
    position = {game["id"]: index for index, game in enumerate(games)}
    game_of = {patch["component"]: patch["game"] for patch in patches}

    assert [(patch["id"], comp_id) for patch in patches for comp_id in required_components(patch)
            if position[game_of[comp_id]] > position[patch["game"]]] == []


def test_source_games_in_one_folder_use_the_same_engine(games, patches):
    engines = {game["id"]: sorted({step["patch_dir_name"] for patch in patches if patch["game"] == game["id"]
                                   for step in patch["steps"] if step["type"] == "source-installer"})
               for game in games if len(game["components"]) > 1}

    assert {game_id: names for game_id, names in engines.items() if len(names) > 1} == {}


def test_every_component_file_is_listed_by_one_game(component_files, components):
    assert sorted(component_files) == sorted(comp["id"] for comp in components)


def test_every_component_has_a_patch_and_every_patch_file_a_component(component_files, patch_files):
    listed = [f"{comp_id}/{patch_id}" for comp_id, comp in component_files.items() for patch_id in comp["patches"]]

    assert [comp_id for comp_id, comp in component_files.items() if not comp["patches"]] == []
    assert sorted(patch_files) == sorted(listed)


def test_every_patch_is_named_after_the_repository_it_builds(patches):
    repositories = {patch["id"]: next(step["url"] for step in patch["steps"] if step["type"] == "git-fetcher")
                    for patch in patches}

    assert {patch["id"]: f"https://github.com/{patch['name']}" for patch in patches} == repositories


def test_every_macro_is_used_by_a_patch(data_dir, patch_files):
    used = {step["macro"] for patch in patch_files.values() for step in patch["steps"] if "macro" in step}

    assert sorted(path.stem for path in (data_dir / "macros").glob("*.json")) == sorted(used)


def test_the_detector_accepts_the_shipped_components_and_patches(tmp_path):
    assert GameDetector([tmp_path]).scan() == []


def test_components_use_only_fields_the_detector_reads(component_files):
    assert [(comp_id, field) for comp_id, comp in component_files.items()
            for field in sorted(comp.keys() - COMPONENT_FIELDS)] == []


def test_every_component_except_the_engine_has_a_steam_app_id(component_files):
    assert [comp_id for comp_id, comp in component_files.items() if not comp.get("steam_app_id")] == ["goldsrc-engine"]


def test_every_patch_lists_its_patched_files(patches):
    assert [patch["id"] for patch in patches if not patch["patched_files"]] == []


def test_every_patch_fetches_a_folder_before_working_on_it(patches):
    problems = []
    for patch in patches:
        fetched = set()
        for step in patch["steps"]:
            if step["type"].endswith("-fetcher"):
                fetched.add(step["patch_dir_name"])
            elif "patch_dir_name" in step and step["patch_dir_name"] not in fetched:
                problems.append((patch["id"], step["type"], step["patch_dir_name"]))

    assert problems == []


def test_every_git_fetch_pins_a_full_stable_commit(steps):
    assert [(patch_id, step.get("stable_commit")) for patch_id, step in steps
            if step["type"] == "git-fetcher"
            and not re.fullmatch(r"[0-9a-f]{40}", step.get("stable_commit", ""))] == []


def test_steps_use_only_tags_the_patching_page_shows(steps, english):
    assert [(patch_id, tag) for patch_id, step in steps for tag in step.get("tags", []) if tag not in TAG_CARDS] == []
    assert sorted({key for key, _ in TAG_CARDS.values()} - english.keys()) == []


def test_downloads_use_https(steps):
    assert [(patch_id, url) for patch_id, step in steps
            for url in [step.get("url", "https://"), *step.get("mirrors", [])] if not url.startswith("https://")] == []


def test_downloads_into_a_clone_come_after_the_clone(patches):
    problems = []
    for patch in patches:
        cloned = set()
        for step in patch["steps"]:
            if step["type"] == "git-fetcher":
                cloned.add(step["patch_dir_name"])
            elif step["type"] == "url-fetcher" and step["patch_dir_name"] not in cloned and any(
                    other["type"] == "git-fetcher"
                    and other["patch_dir_name"] == step["patch_dir_name"] for other in patch["steps"]):
                problems.append((patch["id"], step["url"]))

    assert problems == []


def test_dependency_downloads_match_the_archives_in_build_deps(patches, data_dir):
    problems = []
    for patch in patches:
        images = {(step["patch_dir_name"], step["image"]) for step in patch["steps"] if step["type"] == "dmg-extractor"}
        for fixes in (step for step in patch["steps"] if step["type"] == "patch"):
            clone = fixes["patch_dir_name"]
            expected = build_deps_archives(
                data_dir / "fixes" / "src" / (fixes.get("patch_container") or f"{clone}-base"))
            downloads = sorted(step["destination"] for step in patch["steps"]
                               if step["type"] == "url-fetcher" and step["patch_dir_name"] == clone
                               and (clone, step["destination"]) not in images)
            if downloads != expected:
                problems.append((patch["id"], sorted(set(downloads) ^ set(expected))))

    assert problems == []


def test_build_arguments_go_only_to_waf_and_use_the_placeholders_it_fills_in(steps):
    problems = []
    for patch_id, step in steps:
        for arg in step.get("build_args", []):
            try:
                unknown = placeholders(arg) - WAF_PLACEHOLDERS
            except ValueError as error:
                unknown = {str(error)}
            if step["type"] != "waf-builder" or unknown:
                problems.append((patch_id, step["type"], arg))

    assert problems == []


def test_patch_folders_match_the_patch_steps(steps, data_dir):
    fixes = data_dir / "fixes" / "src"
    containers = {step.get("patch_container") or f"{step['patch_dir_name']}-base"
                  for _, step in steps if step["type"] == "patch"}

    assert sorted(path.name for path in fixes.iterdir() if path.is_dir()) == sorted(containers)
    assert [name for name in sorted(containers) if not list((fixes / name).glob("*.patch"))] == []


def test_vpks_come_from_games_the_patch_requires(games, patches):
    game_of = {patch["component"]: patch["game"] for patch in patches}
    problems = []
    for patch in patches:
        allowed = {patch["game"], *(game_of[comp_id] for comp_id in required_components(patch))}
        for step in patch["steps"]:
            folder = step["vpk_path"].split("/")[0] if step["type"] == "vpk-extractor" else None
            if folder and not any(game["folder"] == folder and game["id"] in allowed for game in games):
                problems.append((patch["id"], step["vpk_path"]))

    assert problems == []


def test_downgrade_hashes_are_lowercase_sha256_or_empty(patches):
    assert [(patch["id"], path) for patch in patches for files in downgraded(patch).values()
            for path, digest in files.items() if not re.fullmatch(r"(?:[0-9a-f]{64})?", digest)] == []


def test_patches_agree_on_the_version_a_game_is_downgraded_to(patches):
    versions = {}
    for patch in patches:
        for comp_id, files in downgraded(patch).items():
            versions.setdefault(comp_id, []).append(files)

    assert [comp_id for comp_id, found in versions.items() if any(files != found[0] for files in found)] == []


def test_every_downgrade_has_a_guide_and_every_guide_a_downgrade(games_by_guide, guides):
    assert sorted(games_by_guide) == sorted(guides)


def test_each_downgrade_guide_belongs_to_one_game(games_by_guide):
    assert {key: sorted(ids) for key, ids in games_by_guide.items() if len(ids) > 1} == {}


def test_guides_use_only_fields_the_registry_reads(guides):
    unknown = []
    for name, guide in guides.items():
        unknown += [(name, field) for field in sorted(guide.keys() - GUIDE_FIELDS)]
        for step in guide.get("steps", []):
            unknown += [(name, field) for field in sorted(step.keys() - GUIDE_STEP_FIELDS)]

    assert unknown == []


def test_guides_use_only_messages_that_exist_in_english(guides, english):
    keys = set()
    for name, guide in guides.items():
        keys.add(guide.get("title", name))
        for step in guide.get("steps", []):
            keys |= {step[field] for field in ("step_title", "step_description", "step_button_text") if step.get(field)}

    assert sorted(keys - english.keys()) == []


def test_locales_json_names_every_locale(data_dir, translations):
    assert sorted(read(data_dir / "locales.json")) == sorted(translations)


def test_translations_keep_the_placeholders_of_the_english_text(translations, english):
    problems = []
    for code, messages in translations.items():
        for key, text in messages.items():
            try:
                if placeholders(text) != placeholders(english.get(key, text)):
                    problems.append((code, key, text))
            except (TypeError, ValueError) as error:
                problems.append((code, key, str(error)))

    assert problems == []


def test_the_code_asks_only_for_messages_that_exist_in_english(pytestconfig, english):
    keys = {key for path in (pytestconfig.rootpath / "patcher").rglob("*.py")
            for key in re.findall(r'\bt\(\s*"(\w+)"', path.read_text(encoding="utf-8"))}

    assert keys
    assert sorted(keys - english.keys()) == []


def test_source_messages_do_not_contain_single_newlines(english):
    problems = [key for key, text in english.items() if "\n" in text.replace("\n\n", "")]

    assert problems == []
