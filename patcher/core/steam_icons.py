import re
from pathlib import Path

ICON_NAME = re.compile(r"[0-9a-f]{40}\.jpg")


class SteamIcons:
    @staticmethod
    def find(app_id: int) -> Path | None:
        cache = Path.home() / "Library" / "Application Support" / "Steam" / "appcache" / "librarycache"
        icons = [path for path in (cache / str(app_id)).glob("*.jpg") if ICON_NAME.fullmatch(path.name)]
        return max(icons, key=lambda path: path.stat().st_mtime, default=None)
