import http.client
import json
import sys
import tempfile
import time
from pathlib import Path

from patcher.core.config_loader import DATA_DIR
from patcher.core.pipeline.fetchers.url_fetcher import download_verified

ATTEMPTS = 3
RETRY_WAIT_SECONDS = 10


def collect_links():
    links = {}
    for folder in ("patches", "macros"):
        for path in sorted((DATA_DIR / folder).rglob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            for step in data["steps"] if folder == "patches" else data:
                if step.get("type") == "url-fetcher":
                    for url in [step["url"], *step.get("mirrors", [])]:
                        links.setdefault((url, step["sha256"]), set()).add(f"data/{path.relative_to(DATA_DIR)}")
    return links


def check(url, sha256, folder):
    for attempt in range(1, ATTEMPTS + 1):
        try:
            download_verified(url, folder / "download", sha256, lambda: None)
            return None
        except (OSError, ValueError, http.client.HTTPException) as error:
            if attempt == ATTEMPTS:
                return str(error)
            time.sleep(RETRY_WAIT_SECONDS)


def main(report_path):
    broken = []
    with tempfile.TemporaryDirectory() as temp_dir:
        for (url, sha256), files in sorted(collect_links().items()):
            error = check(url, sha256, Path(temp_dir))
            print(f"FAIL {url}: {error}" if error else f"ok   {url}", flush=True)
            if error:
                broken.append(f"- {url} ({', '.join(sorted(files))}): {error}")

    if broken:
        Path(report_path).write_text(
            f"These download links failed {ATTEMPTS} times in a row:\n\n" + "\n".join(broken) + "\n", encoding="utf-8")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
