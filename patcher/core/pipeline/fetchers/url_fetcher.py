import hashlib
import http.client
import logging
import re
import tempfile
import urllib.request
from pathlib import Path

from patcher.core.models import Component, UrlFetchStepConfig, Game
from patcher.core.pipeline.base import BaseStep
from patcher.core.pipeline.registry import step

logger = logging.getLogger(__name__)


def download_verified(url: str, destination: Path, sha256: str, raise_if_stopped):
    if not re.fullmatch(r"[0-9a-fA-F]{64}", sha256):
        raise ValueError(f"Expected a 64-character SHA-256 checksum for {url}")

    request = urllib.request.Request(url, headers={"User-Agent": "HLPatcher"})
    digest = hashlib.sha256()
    destination.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(dir=destination.parent) as temp_dir:
        temporary_path = Path(temp_dir) / destination.name
        raise_if_stopped()
        with urllib.request.urlopen(request, timeout=30) as response, temporary_path.open("wb") as output:
            while chunk := response.read(64 * 1024):
                raise_if_stopped()
                digest.update(chunk)
                output.write(chunk)
        raise_if_stopped()

        actual = digest.hexdigest()
        if actual != sha256.lower():
            raise ValueError(f"SHA-256 mismatch for {url}: expected {sha256}, got {actual}")
        temporary_path.replace(destination)


@step("url-fetcher", config=UrlFetchStepConfig)
class UrlFetcherStep(BaseStep):
    def execute(self, game: Game, comp: Component, step_config: UrlFetchStepConfig):
        destination = self.context.working_dir / step_config.patch_dir_name / step_config.destination
        if destination.is_file():
            with destination.open("rb") as file:
                if hashlib.file_digest(file, "sha256").hexdigest() == step_config.sha256.lower():
                    logger.info(f"{destination.name} is already downloaded")
                    return

        urls = [step_config.url, *step_config.mirrors]
        for number, url in enumerate(urls, start=1):
            logger.info(f"Downloading from {url}")
            try:
                download_verified(url, destination, step_config.sha256, self.context.executor.raise_if_stopped)
                return
            except (OSError, ValueError, http.client.HTTPException) as error:
                if number == len(urls):
                    raise RuntimeError(f"Couldn't download {destination.name}: {error}") from error
                logger.warning(f"Download from {url} failed, trying the next link: {error}")
