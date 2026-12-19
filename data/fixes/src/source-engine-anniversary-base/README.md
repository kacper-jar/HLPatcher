# 01_local_deps.patch

Adds local dependency build support via build_deps.py, ported from `source-engine-base`.

# 02_steam_launcher.patch

Adds `steam_launcher` target to `launcher_main` that executes `hl2_launcher.sh` (Valve's original `hl2.sh`) next to it,
adding `-game <game>` for the game set with `--build-games` unless the arguments already contain `-game`. Same as in
`source-engine-base`.

# 03_glyph_load_fallback.patch

Retries loading a glyph without hinting and logs instead of quitting when that fails too.

# 04_hud_textures_null.patch

Frees the HUD texture data only when its script loaded.

# 05_hl1_build.patch

Allows Half-Life: Source (`--build-games=hl1`) to compile.

# 06_shared_engine_build.patch

Fixes an issue where most of the engine was compiled again for the second game. `hl2_complete` has extra install
targets, which shifted the target numbers waf puts in object file names. Building the `game/` folders last keeps the
engine's numbers the same for both games.
