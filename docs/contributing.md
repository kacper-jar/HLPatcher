---
description: Set up HLPatcher for development, run the tests, test patches against real game files and open a pull request.
---

# Contributing

Thank you for your interest in contributing to **HLPatcher**! We appreciate your help in making classic Valve games
accessible on Apple Silicon Macs. This guide will help you get started with setting up your development environment,
making changes and submitting a pull request.

## Getting Started

### Fork the Repository

First, create a fork of the [HLPatcher repository](https://github.com/kacper-jar/HLPatcher) on GitHub. This gives you
your own copy of the project to work on.

### Clone Your Fork

Clone your forked repository to your local machine:

```bash
git clone https://github.com/YOUR_USERNAME/HLPatcher.git
cd HLPatcher
```

## Project Structure

Here is a quick overview of the project's structure to help you navigate the codebase:

- `.github/`: GitHub Actions workflows and issue templates.
    - `workflows/tests.yml`: Runs all the tests when a pull request changes something they use.
    - `workflows/commitlint.yml`: Validates commit messages against Conventional Commits.
    - `workflows/release.yml`: Runs the tests and builds every game when a tag is pushed, then creates a ZIP archive and opens a draft GitHub Release.
    - `workflows/check_builds.yml`: Checks that the games still download, patch and compile. Pull requests that change `data/patches/`, `data/macros/` or the patches in `data/fixes/` build only the games they affect, while releases and manual runs build all of them.
    - `workflows/docs.yml`: Builds and deploys Zensical documentation.
    - `workflows/check_download_links.yml`: Downloads every link and mirror in `data/patches/` and `data/macros/` and checks its SHA-256, every Monday and on pull requests that change those folders. Scheduled runs list the links that still fail after 3 tries in an issue, commenting on the open one if there is one.
- `data/`: Game data, patches, guides, and localization files. Their formats are described in [Data Files](#data-files).
    - `components/`: Game component definitions used by the patcher, one JSON file per component.
    - `fixes/`: Source code patches applied to the fetched projects before they're built.
    - `guides/`: Game downgrade guides shown to the user (JSON format).
    - `locales/`: Translation files for each supported language.
    - `macros/`: Step lists shared by several patches, one JSON file per macro.
    - `patches/`: What HLPatcher builds and installs for each component, one folder per component and one JSON file per patch.
    - `games.json`: Supported game installs (Steam folder, launcher, engine) used for game detection.
    - `locales.json`: Language mappings.
- `docs/`: Documentation source files (Zensical).
- `overrides/`: Material theme overrides - homepage title and link preview tags.
- `patcher/`: Main application source code.
    - `patcher.core`: Core logic - game detection, patching, models, i18n, update checker, and pipeline.
    - `patcher.ui`: CustomTkinter-based GUI - pages, navigation, router, and base components.
- `tests/`: Unit and integration tests (pytest).
    - `tests/core/`: Tests for game detection, patching logic, i18n, and models.
    - `tests/ui/`: Tests for UI pages.
- `patcher.sh`: Bootstrap shell script that sets up standalone Python and launches the app.
- `crowdin.yml`: Crowdin localization configuration.
- `commitlint.config.js`: Commit message linting rules.
- `zensical.toml`: Zensical documentation configuration.
- `requirements.txt`: Runtime dependencies.
- `requirements-dev.txt`: Development dependencies.

## Data Files

The files in `data/` list the games HLPatcher supports, how it builds and installs each one, and the downgrade guides
it shows. Adding or changing a game usually means editing only these files. `tests/data/test_data_files.py` checks
most of the rules below, so a broken data file fails the tests before it can be merged.

### games.json

#### Description

A list of the game installs HLPatcher looks for in the games folder. HLPatcher patches games in the order they're
listed, so a game must come after every game its components require.

#### Fields

| Key               | Required | Description                                                                                                                                        |
|:------------------|:---------|:---------------------------------------------------------------------------------------------------------------------------------------------------|
| `id`              | Yes      | Unique name of the game install.                                                                                                                   |
| `folder`          | Yes      | Folder name inside the games folder, for example `Half-Life 2`.                                                                                    |
| `install_marker`  | Yes      | File in that folder that shows the game is installed, for example `hl2_osx`.                                                                       |
| `launcher`        | Yes      | File in that folder that Steam runs to start the game, for example `hl2.sh`. HLPatcher replaces it with its own launcher.                          |
| `engine_type`     | Yes      | `GoldSrc` or `Source`.                                                                                                                             |
| `components`      | Yes      | The game's component `id`s, in the order HLPatcher lists and patches them. Each needs a `components/<id>.json` file and can't be listed twice.     |
| `fallback_marker` | No       | If `install_marker` is missing, the game still counts as installed when one of its component subfolders has this file, for example `gameinfo.txt`. |

A key HLPatcher doesn't know stops the scan of the games folder with an error.

#### Examples

```json
[
  {
    "id": "half-life-2",
    "folder": "Half-Life 2",
    "install_marker": "hl2_osx",
    "launcher": "hl2.sh",
    "engine_type": "Source",
    "components": [
      "half-life-2",
      "half-life-2-lost-coast",
      "half-life-2-episodic",
      "half-life-source"
    ]
  },
  {
    "id": "counter-strike-source",
    "folder": "Counter-Strike Source",
    "install_marker": "hl2_osx",
    "launcher": "hl2.sh",
    "engine_type": "Source",
    "components": [
      "counter-strike-source"
    ],
    "fallback_marker": "gameinfo.txt"
  }
]
```

### components/*.json

#### Description

Each file holds one component: a part of a game HLPatcher can patch, such as a mod folder or the engine. The file is
named after the component's `id`, for example `half-life-2-lost-coast.json`, and its game is the one that lists it in
`games.json`.

HLPatcher shows a component as already patched when all the `patched_files` of one of its patches exist and the game
still has HLPatcher's `launcher`. If Steam puts Valve's launcher back, every component of that game can be patched
again. So can a component whose `auto_select` dependency needs patching.

#### Fields

| Key            | Required | Description                                                                                                                                                                   |
|:---------------|:---------|:------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `name`         | Yes      | Name shown in HLPatcher.                                                                                                                                                      |
| `subfolder`    | Yes      | Folder inside the game folder, for example `hl2`. The component is only offered when this folder exists. Empty for the GoldSrc engine, which lives in the game folder itself. |
| `patches`      | Yes      | Names of the component's files in [patches/](#patchesjson), without `.json`. HLPatcher preselects the first one that can be used.                                             |
| `auto_select`  | No       | Patch this component whenever one that requires it is selected. It gets no checkbox of its own. Used for the GoldSrc engine.                                                  |
| `steam_app_id` | No       | Steam app ID. Used to show the game's icon on the patching page.                                                                                                              |

The scan of the games folder stops with an error when a game lists a component that has no file, or when a component is
listed more than once.

#### Examples

```json
{
  "name": "Half-Life 2: Lost Coast",
  "steam_app_id": 340,
  "subfolder": "lostcoast",
  "patches": [
    "source-engine"
  ]
}
```

### patches/*/*.json

#### Description

Each file holds one patch: what HLPatcher builds for a component and what the game needs first. It's in a folder named
after the component and is named after the repository, for example `half-life-2-lost-coast/source-engine.json`.

Source games in the same game folder, like Half-Life 2 and Lost Coast, must use the same engine, because it's installed
into the `bin` folder they share.

#### Fields

| Key               | Required | Description                                                                                                                                                                                        |
|:------------------|:---------|:---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `name`            | Yes      | Repository the patch builds, as `author/repo`, for example `nillerusr/source-engine`.                                                                                                              |
| `patched_files`   | Yes      | Files and folders the component's `subfolder` contains once it's patched. All of them must be there. Patterns like `dlls/*_arm64.dylib` work too.                                                  |
| `steps`           | Yes      | Steps that download, build and install the patch, run in order. See [Step Types](#step-types). A step can also name a macro instead, as described in [macros/*.json](#macrosjson).                 |
| `requires`        | No       | Games the patch needs installed, patched or downgraded. See [Requirements](#requirements).                                                                                                         |
| `downgrade_group` | No       | Downgrade guide to show. Set it when patches of several components share one guide, like `hl2` for Half-Life 2, Lost Coast and the episodes. Defaults to the `subfolder` of the game to downgrade. |
| `estimated_time`  | No       | Minutes the patch takes. Source patches share one engine build, which HLPatcher counts separately.                                                                                                 |
| `estimated_space` | No       | Free space the patch needs, in MB.                                                                                                                                                                 |

The scan of the games folder stops with an error when a component lists a patch that has no file, when `requires`
names a component or patch that doesn't exist, or when a patch has a key HLPatcher doesn't know.

##### Requirements

Every key is optional and lists components by their `id`.

| Key          | Description                                                                                                                                                                                                                                              |
|:-------------|:---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `installed`  | Components that must be installed.                                                                                                                                                                                                                       |
| `patched`    | Components that must be patched too, each with a list of the patches that work. HLPatcher adds the ones with `auto_select` by itself.                                                                                                                    |
| `downgraded` | Components that must be downgraded, each with the files to check: paths relative to the game folder, mapped to a lowercase SHA-256, or to `""` when the file only has to exist. HLPatcher stays on the Downgrade Required page until every file matches. |

When none of a game's patches can be used, for example because a game they need isn't installed, the Select Patches page
shows "No patch available" and HLPatcher skips that game.

##### Step Types

Every step has a `type`, one of the steps below, which decides the other fields it takes. Steps work in
`/tmp/HLPatcher/<patch_dir_name>`, and patches with the same `patch_dir_name` share that folder, so one clone and one
build can serve several components. A patch must fetch a folder before its other steps use it. An unknown `type`, or a
field the step doesn't take, stops the scan of the games folder with an error.

A step can also have `tags`. While the step runs, the patching page shows a card for each one: `long` warns that the
step may take a while, and `heavy` that the Mac may slow down. Every build step in `patches/` has `heavy`, and the
Source engine builds also have `long`.

###### git-fetcher

Clones a repository into `/tmp/HLPatcher/<patch_dir_name>`. In Stable mode, or with `force_stable`, it fetches only
`stable_commit`. Otherwise it clones the latest commit of `branch`. When the folder already exists the step does
nothing, so patches sharing `patch_dir_name` clone once.

| Field             | Required | Description                                                                                                                                   |
|:------------------|:---------|:----------------------------------------------------------------------------------------------------------------------------------------------|
| `url`             | Yes      | Repository to clone. Must start with `https://`.                                                                                              |
| `patch_dir_name`  | Yes      | Folder in `/tmp/HLPatcher` to clone into, for example `source-engine`.                                                                        |
| `stable_commit`   | Yes      | Full 40-character commit hash used in Stable mode. The Update Stable Commits workflow moves it to the latest commit and opens a pull request. |
| `branch`          | No       | Branch to clone in Latest mode. Defaults to the repository's default branch.                                                                  |
| `force_stable`    | No       | `true` to use `stable_commit` in Latest mode too. Defaults to `false`.                                                                        |
| `skip_submodules` | No       | Names of Git submodules to leave out. Defaults to none.                                                                                       |

###### url-fetcher

Downloads a file to `<patch_dir_name>/<destination>` and checks its SHA-256, trying the mirrors when a link fails. When
the file is already there with the right SHA-256, the step does nothing. `archive-installer` copies files out of a
download saved as `archive.tmp`.

| Field            | Required | Description                                                                                                                                                  |
|:-----------------|:---------|:-------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `url`            | Yes      | File to download. Must start with `https://`.                                                                                                                |
| `mirrors`        | No       | More links to the same file, tried in order when a download fails or doesn't match `sha256`. Each must start with `https://`.                                |
| `sha256`         | Yes      | SHA-256 of the file, as 64 hex characters. The step fails when no link gives a matching file.                                                                |
| `patch_dir_name` | Yes      | Folder in `/tmp/HLPatcher` to download into.                                                                                                                 |
| `destination`    | No       | Path of the file inside `patch_dir_name`, for example `thirdparty/downloads/zlib-1.4.tar.gz`. Defaults to `archive.tmp`, the file `archive-installer` reads. |

###### dmg-extractor

Mounts a disk image that a `url-fetcher` step downloaded and copies one folder out of it, for example
`SDL2.framework`. When the folder is already in `output_dir`, the step does nothing.

| Field            | Required | Description                                                                      |
|:-----------------|:---------|:---------------------------------------------------------------------------------|
| `patch_dir_name` | Yes      | Folder in `/tmp/HLPatcher` holding the disk image.                               |
| `image`          | Yes      | Path of the disk image inside `patch_dir_name`, for example `3rdparty/SDL2.dmg`. |
| `folder`         | Yes      | Folder in the disk image to copy, for example `SDL2.framework`.                  |
| `output_dir`     | No       | Folder in `patch_dir_name` to copy it into. Defaults to `patch_dir_name` itself. |

###### patch

Applies every `.patch` file from a folder in [`data/fixes/src/`](#fixessrc) to `/tmp/HLPatcher/<patch_dir_name>` with
`patch -p1`, in name order, skipping patches that are already applied. If a patch doesn't apply, patching stops. The
step runs once per folder in a patching run.

| Field             | Required | Description                                                                                |
|:------------------|:---------|:-------------------------------------------------------------------------------------------|
| `patch_dir_name`  | Yes      | Folder in `/tmp/HLPatcher` to patch.                                                       |
| `patch_container` | No       | Folder in `data/fixes/src/` to take the patches from. Defaults to `<patch_dir_name>-base`. |

###### waf-builder

Runs `./waf configure` with `build_args`, then builds and installs into `<patch_dir_name>/output`.

| Field            | Required | Description                                                                                                                        |
|:-----------------|:---------|:-----------------------------------------------------------------------------------------------------------------------------------|
| `patch_dir_name` | Yes      | Folder in `/tmp/HLPatcher` to build.                                                                                               |
| `build_args`     | No       | Arguments for `./waf configure`, for example `["-T", "release", "--build-games=hl2"]`. `{working_dir}` becomes the working folder. |

###### cmake-builder

Runs `build_deps.py`, then configures, builds and installs with CMake into `<patch_dir_name>/output`.

| Field            | Required | Description                          |
|:-----------------|:---------|:-------------------------------------|
| `patch_dir_name` | Yes      | Folder in `/tmp/HLPatcher` to build. |

###### generic-installer

Copies everything in `<patch_dir_name>/output` into the game folder.

| Field            | Required | Description                                        |
|:-----------------|:---------|:---------------------------------------------------|
| `patch_dir_name` | Yes      | Folder in `/tmp/HLPatcher` whose `output` to copy. |

###### goldsrc-engine-installer

Copies `<patch_dir_name>/output` and SDL2 into the game folder, then replaces `hl_osx` with the Xash3D engine and
`hl.sh` with the Steam launcher, keeping Valve's script as `hl_launcher.sh`.

| Field            | Required | Description                                          |
|:-----------------|:---------|:-----------------------------------------------------|
| `patch_dir_name` | Yes      | Folder in `/tmp/HLPatcher` holding the built engine. |

###### source-installer

Copies the engine's `bin` folder and the component's folder from `<patch_dir_name>/output` into the game folder, points
the libraries at the copies in `bin`, and replaces `hl2_osx` and `hl2.sh` with the new launchers, keeping Valve's script
as `hl2_launcher.sh`.

| Field              | Required | Description                                                                                                                 |
|:-------------------|:---------|:----------------------------------------------------------------------------------------------------------------------------|
| `patch_dir_name`   | Yes      | Folder in `/tmp/HLPatcher` holding the built engine and game.                                                               |
| `install_from`     | No       | Folder in `<patch_dir_name>/output` to copy into the component's subfolder. Defaults to `subfolder`. Lost Coast uses `hl2`. |
| `extra_folders`    | No       | More folders in `<patch_dir_name>/output` to copy, each into the folder of the same name in the game folder.                |
| `steam_executable` | No       | Another file Steam starts, like `hl2mp.exe`, to replace with the launcher.                                                  |

###### archive-installer

Copies files out of the zip or tar archive that `url-fetcher` downloaded into the game folder.

| Field            | Required | Description                                                                                                                                                                          |
|:-----------------|:---------|:-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `patch_dir_name` | Yes      | Folder in `/tmp/HLPatcher` holding the archive.                                                                                                                                      |
| `output_dir`     | No       | Folder in the game folder to copy the files into. Defaults to the game folder itself.                                                                                                |
| `file_pattern`   | No       | Pattern for the files to copy, for example `*.ttf`. Matching files are copied without their folders. The step fails when nothing matches or two files share a name. Defaults to `*`. |

###### vpk-extractor

Copies files out of a game's VPK archive into the component's subfolder.

| Field        | Required | Description                                                                                                                                                |
|:-------------|:---------|:-----------------------------------------------------------------------------------------------------------------------------------------------------------|
| `vpk_path`   | Yes      | Path to the VPK from the games folder, for example `Half-Life 2/hl2/hl2_misc_dir.vpk`. Must belong to the component's game or a game the patch requires.   |
| `files`      | Yes      | Paths of the files to copy out of the VPK. A missing file is logged and skipped.                                                                           |
| `output_dir` | No       | Folder in the component's subfolder to copy the files into. Defaults to the subfolder itself.                                                              |

#### Examples

```json
{
  "name": "nillerusr/source-engine",
  "patched_files": [
    "bin/libclient.dylib",
    "bin/libserver.dylib"
  ],
  "requires": {
    "downgraded": {
      "half-life-2-lost-coast": {
        "lostcoast/bin/client.dylib": "caeec4bdea829dd9658db9348e20f032d6b4c2275a07637b72e47fbaf0ef7aa8",
        "lostcoast/bin/server.dylib": "8645ca9e54c9ed2caf31590a9561c167d71fcd40d170e1d91b66acfc03c98174"
      }
    }
  },
  "downgrade_group": "hl2",
  "estimated_time": 3,
  "estimated_space": 25,
  "steps": [
    {
      "type": "git-fetcher",
      "url": "https://github.com/nillerusr/source-engine",
      "patch_dir_name": "source-engine",
      "stable_commit": "9f9a2053b7a449ec8389c3eeaad693aa113396ec",
      "force_stable": false
    },
    {
      "macro": "source-engine-dependencies",
      "patch_dir_name": "source-engine"
    },
    {
      "type": "patch",
      "patch_dir_name": "source-engine"
    },
    {
      "type": "waf-builder",
      "patch_dir_name": "source-engine",
      "build_args": ["-T", "release", "--prefix=", "--build-games=hl2"]
    },
    {
      "type": "source-installer",
      "patch_dir_name": "source-engine",
      "install_from": "hl2"
    }
  ]
}
```

### macros/*.json

#### Description

Each file is a macro: a list of steps that several patches share. The file name, without `.json`, is the macro's
name. A patch uses a macro with a step that has a `macro` field instead of `type`. HLPatcher replaces that step with
the macro's steps and copies its other fields, such as `patch_dir_name`, into each one. Every macro must be used by at
least one patch.

`source-engine-dependencies.json` has a `url-fetcher` step for each archive that `build_deps.py` unpacks to build the
Source engine's dependencies.

#### Examples

```json
[
  {
    "type": "url-fetcher",
    "url": "https://zlib.net/fossils/zlib-1.4.tar.gz",
    "mirrors": [
      "https://github.com/madler/zlib/releases/download/v1.4/zlib-1.4.tar.gz"
    ],
    "sha256": "02dd159783677a749c04adbdd02b55b8a2bcc7e054f51b76b549199a916ad584",
    "destination": "thirdparty/downloads/zlib-1.4.tar.gz"
  }
]
```

### guides/*.json

#### Description

Each file holds the downgrade guide for one downgrade group and is named after it: the patches' `downgrade_group`, or
the `subfolder` of the game to downgrade when they have none. Every group needs exactly one guide, and a guide covers one
game.

#### Fields

| Key                        | Required | Description                                                                           |
|:---------------------------|:---------|:--------------------------------------------------------------------------------------|
| `title`                    | Yes      | Message key of the guide window's title.                                              |
| `steps`                    | Yes      | The guide's steps, shown as cards in order.                                           |
| `steps[].step_title`       | Yes      | Message key of the step's title.                                                      |
| `steps[].step_description` | Yes      | Message key of the step's text.                                                       |
| `steps[].step_command`     | No       | Shell command shown under the text with a Copy button. Plain text, not a message key. |
| `steps[].step_button_url`  | No       | Link the step's button opens. The step only gets a button when this is set.           |
| `steps[].step_button_text` | No       | Message key of the button's text. Defaults to "Open Link".                            |

Message keys come from `locales/en-US.json`.

#### Examples

```json
{
  "title": "guide_portal_title",
  "steps": [
    {
      "step_title": "guide_portal_step1_title",
      "step_description": "guide_portal_step1_desc"
    },
    {
      "step_title": "guide_portal_step2_title",
      "step_description": "guide_portal_step2_desc"
    }
  ]
}
```

### locales/*.json

#### Description

One file per language, named after its language code. `en-US.json` holds the English messages: it's the source for
every translation and the fallback for missing ones. The other files come from
[Crowdin](https://crowdin.com/project/hlpatcher), so don't edit them by hand.

#### Fields

Each key is a message key the code asks for, and its value is the message text. Every key the code uses must exist in
`en-US.json`. The code fills in placeholders like `{count}`, so every translation must keep the placeholders of its
English message. Separate paragraphs with a blank line (`\n\n`). A single line break fails the tests.

#### Examples

```json
{
  "btn_next": "Next",
  "summary_time_est": "~{mins} minutes",
  "downgrade_group_others": " (and {count} others)"
}
```

### locales.json

#### Description

Names of the languages shown in the language menu.

#### Fields

Each key is a language code with a file in `locales/`, and its value is the language's name in that language. Every
file in `locales/` needs an entry.

#### Examples

```json
{
  "en-US": "English",
  "fr-FR": "Français",
  "pl-PL": "Polski"
}
```

### fixes/src/

#### Description

Each folder holds the patches for one project. It's named `<patch_dir_name>-base` unless a `patch` step sets
`patch_container`. Every folder must belong to a `patch` step and hold at least one patch.

#### Files

- `NN_name.patch`: a patch applied with `patch -p1`. Patches apply in name order, so they're numbered.
- `README.md`: a heading for each patch with a short description of what it does.

#### Examples

```
fixes/src/source-engine-base/
├── 01_fixes.patch
├── 02_local_deps.patch
├── 03_notch_mouse_y_fix.patch
├── 04_steam_launcher.patch
└── README.md
```

```markdown
# 01_fixes.patch

Bug fixes allowing the source engine to successfully compile on macOS.

# 02_local_deps.patch

Adds local dependency build support via build_deps.py.
```

## Running Locally

Run the bootstrap script from the repository root.

```bash
./patcher.sh
```

The script downloads standalone Python into `.python` on first run, installs runtime dependencies, and launches the HLPatcher UI.

!!! tip "Debug Mode"
    You can launch HLPatcher in debug mode by passing the `debug` argument to `patcher.sh`:
    ```bash
    ./patcher.sh debug
    ```
    This can be helpful when troubleshooting patching-related issues.

## Testing Changes

### Automated Testing

We use `pytest` for testing on **macOS** (matching the CI environment). 
Run `./patcher.sh debug` once to install the test dependencies, then run the full suite from the repository root.

```bash
./.python/python/bin/python3 -m pytest
```

This will also generate a coverage report for the `patcher/` package. The configuration is defined in `pytest.ini`.

!!! important
    All tests must pass before a Pull Request can be merged. CI runs them on every PR that changes something they use.

If you are adding a new feature, please add tests to cover it.

### Manual Testing

To test patches against actual game files, you can use the [HLPatcher Test Environment Builder](https://github.com/kacper-jar/HLPatcher-test-env-builder) tool. It automatically downloads and sets up clean testing environments by fetching games directly via Steam, eliminating the need to manually download games through the Steam client.

!!! important "Steam Account Prerequisites & Login Flow"
    - You must sign in with a Steam account that already owns all the games you intend to download.
    - The internal downloading tool does not keep you logged in between tasks. As a result, you will need to scan a new QR code with your Steam mobile app for each individual game as it begins downloading.

#### Getting Started

Clone the repository and install the dependencies:

```bash
git clone https://github.com/kacper-jar/HLPatcher-test-env-builder.git
cd HLPatcher-test-env-builder
python3 -m pip install -r requirements.txt
```

Then run the builder:

```bash
python3 builder.py
```

#### Workflow

The builder will guide you through the following steps in a terminal UI:

1. **Target directory** – Enter the path where the test environment should be created.
2. **Preset selection** – Choose a preset that determines which games to download.
3. **Summary** – Review the components that will be installed.
4. **Installation** – The builder downloads game files via Steam, authenticating with QR codes as needed, and merges everything into the target directory.

Once the environment is ready, point HLPatcher at the target directory to test your patches.

## Commit Message Convention

We follow the **Conventional Commits** style to keep the commit history readable.

Each commit message should follow this format:

```
<type>: <short description>
```

### Common Types

| Type         | Description                              | Example                                          |
|:-------------|:-----------------------------------------|:-------------------------------------------------|
| **feat**     | A new feature                            | `feat: add Half-Life 2 support`                  |
| **fix**      | A bug fix                                | `fix: prevent crash when steam path is missing`  |
| **docs**     | Documentation only changes               | `docs: update installation guide`                |
| **style**    | Code style changes (formatting, etc.)    | `style: reformat patcher.py with Black`          |
| **refactor** | Refactoring without changing behavior    | `refactor: extract game detection into helper`   |
| **perf**     | Performance improvements                 | `perf: reduce GoldSrc build time`                |
| **test**     | Adding or updating tests                 | `test: add regression tests for source engine`   |
| **build**    | Changes to build scripts or dependencies | `build: upgrade customtkinter to 5.2.2`          |
| **ci**       | Changes to CI configuration              | `ci: add coverage upload step to tests workflow` |
| **chore**    | Other changes                            | `chore: update license year`                     |
| **revert**   | Reverts a previous commit                | `revert: feat: add Half-Life 2 support`          |

### Tips for Good Commit Messages

- Keep it under 72 characters.
- Use the imperative mood: "add support" not "added support".
- Explain *what* changed and *why*, not *how*.

## Submitting a Pull Request

1. Create a new branch for your change: `git checkout -b feat/my-feature`.
2. Make your changes and test them locally.
3. Commit following the [Commit Message Convention](#commit-message-convention).
4. Push your branch: `git push origin feat/my-feature`.
5. Open a Pull Request against the `main` branch.
6. Provide a clear description of what you changed and why.

!!! note
    All test cases must pass in order for the Pull Request to be merged.

We will review your PR and provide feedback. Thank you for contributing!
