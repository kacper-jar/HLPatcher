# 01_local_deps.patch

Adds local dependency build support via build_deps.py, ported from `source-engine-base`.

# 02_download_retry.patch

Adds download retry logic for unreliable connections when downloading dependencies. Same as in `source-engine-base`.

# 03_steam_launcher.patch

Adds `steam_launcher` target to `launcher_main` that executes `hl2_launcher.sh` (Valve's original `hl2.sh`) next to it,
adding `-game <game>` for the game set with `--build-games` unless the arguments already contain `-game`. Same as in
`source-engine-base`.

# 04_glyph_load_fallback.patch

Retries loading a glyph without hinting and logs instead of quitting when that fails too.

# 05_hud_textures_null.patch

Frees the HUD texture data only when its script loaded.
