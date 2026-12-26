import logging
import re
from pathlib import Path

LIBRARY_PATH = re.compile(r'"path"\s+"((?:[^"\\]|\\.)*)"')

logger = logging.getLogger(__name__)


class SteamLibraries:
    @staticmethod
    def find() -> list[Path]:
        steam = Path.home() / "Library" / "Application Support" / "Steam"
        list_file = steam / "config" / "libraryfolders.vdf"
        try:
            listed = LIBRARY_PATH.findall(list_file.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            logger.info(f"Couldn't read {list_file}: {e}")
            listed = []

        libraries = dict.fromkeys([steam, *(Path(re.sub(r"\\(.)", r"\1", path)) for path in listed)])
        folders = [library / "steamapps" / "common" for library in libraries]
        found = [folder for folder in folders if folder.is_dir()]
        logger.info(f"Steam libraries found: {', '.join(map(str, found)) or 'none'}")
        return found
