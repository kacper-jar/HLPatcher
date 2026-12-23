import shutil
import subprocess
from functools import cached_property
from pathlib import Path

AVAILABLE_SPACE_SCRIPT = """
ObjC.import("Foundation")
function run([path]) {
    const key = "NSURLVolumeAvailableCapacityForImportantUsageKey"
    return $.NSURL.fileURLWithPath(path).resourceValuesForKeysError($([key]), null).objectForKey(key).js
}
"""


class DiskSpace:
    def __init__(self, path: Path):
        self._path = path
        self.free = shutil.disk_usage(path).free

    @cached_property
    def available(self) -> int:
        command = ["osascript", "-l", "JavaScript", "-e", AVAILABLE_SPACE_SCRIPT, str(self._path)]
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=5)
            return max(self.free, int(result.stdout))
        except (OSError, subprocess.SubprocessError, ValueError):
            return self.free
