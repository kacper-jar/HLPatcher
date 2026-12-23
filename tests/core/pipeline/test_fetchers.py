import hashlib
import http.server
import threading
import time

import pytest

from patcher.core import EngineType, Game, GitFetchStepConfig, PatchMode, UrlFetchStepConfig
from patcher.core.pipeline.fetchers import GitFetcher, UrlFetcherStep

HLSDK_URL = "https://github.com/FWGS/hlsdk-portable"
HLSDK_STABLE = "5bc5beca6bd4642ebf9681e132a9756ae68ef653"


def hlsdk_config(**fields):
    fields = {"url": HLSDK_URL, "patch_dir_name": "hlsdk-portable-hlfixed", "branch": "hlfixed",
              "stable_commit": HLSDK_STABLE, **fields}
    return GitFetchStepConfig("git-fetcher", **fields)


def url_config(url, sha256="0" * 64, **fields):
    return UrlFetchStepConfig("url-fetcher", url=url, patch_dir_name="dejavu-fonts", sha256=sha256, **fields)


@pytest.fixture
def fetch(step_context, make_component):
    comp = make_component("Half-Life", "valve", engine_type=EngineType.GOLDSRC)
    game = Game("Half-Life", step_context.steam_library_path / "Half-Life", EngineType.GOLDSRC, [comp])
    return lambda step_class, config: step_class(step_context).execute(game, comp, config)


@pytest.fixture
def hlsdk_dir(step_context):
    return str(step_context.working_dir / "hlsdk-portable-hlfixed")


def test_git_fetcher_clones_the_branch_shallowly(fetch, hlsdk_dir, mock_run_command):
    fetch(GitFetcher, hlsdk_config())

    assert mock_run_command.commands == [
        (["git", "clone", "--recursive", "--shallow-submodules", "--depth", "1", "-b", "hlfixed", HLSDK_URL,
          hlsdk_dir], None),
    ]


def test_git_fetcher_clones_the_default_branch_when_none_is_set(fetch, hlsdk_dir, mock_run_command):
    fetch(GitFetcher, hlsdk_config(branch=""))

    assert mock_run_command.commands == [
        (["git", "clone", "--recursive", "--shallow-submodules", "--depth", "1", HLSDK_URL, hlsdk_dir], None),
    ]


def test_git_fetcher_fetches_only_the_stable_commit_in_stable_mode(step_context, fetch, hlsdk_dir, mock_run_command):
    step_context.patch_mode = PatchMode.STABLE

    fetch(GitFetcher, hlsdk_config())

    assert mock_run_command.commands == [
        (["git", "init", "--quiet", hlsdk_dir], None),
        (["git", "remote", "add", "origin", HLSDK_URL], hlsdk_dir),
        (["git", "fetch", "--depth", "1", "origin", HLSDK_STABLE], hlsdk_dir),
        (["git", "checkout", "--quiet", "FETCH_HEAD"], hlsdk_dir),
        (["git", "submodule", "update", "--init", "--recursive", "--depth", "1"], hlsdk_dir),
    ]


@pytest.mark.parametrize("mode", PatchMode)
def test_git_fetcher_leaves_out_skipped_submodules(step_context, fetch, mock_run_command, mode):
    step_context.patch_mode = mode

    fetch(GitFetcher, hlsdk_config(skip_submodules=["thirdparty-fex", "lib"]))

    with_submodules = [cmd for cmd, _ in mock_run_command.commands if "--recursive" in cmd]
    assert [cmd[:6] for cmd in with_submodules] == [
        ["git", "-c", "submodule.thirdparty-fex.update=none", "-c", "submodule.lib.update=none",
         "clone" if mode == PatchMode.LATEST else "submodule"],
    ]


def test_git_fetcher_uses_the_stable_commit_when_forced(fetch, hlsdk_dir, mock_run_command):
    fetch(GitFetcher, hlsdk_config(force_stable=True))

    assert (["git", "fetch", "--depth", "1", "origin", HLSDK_STABLE], hlsdk_dir) in mock_run_command.commands


@pytest.mark.parametrize("commit", ["5bc5bec", "5bc5beca6bd4", ""], ids=["7-characters", "12-characters", "missing"])
def test_git_fetcher_refuses_a_stable_commit_that_is_not_a_full_hash(step_context, fetch, mock_run_command, commit):
    step_context.patch_mode = PatchMode.STABLE

    with pytest.raises(ValueError, match="not a full 40-character commit hash"):
        fetch(GitFetcher, hlsdk_config(stable_commit=commit))

    assert mock_run_command.commands == []


def test_git_fetcher_skips_an_existing_checkout(step_context, fetch, mock_run_command):
    (step_context.working_dir / "hlsdk-portable-hlfixed").mkdir()

    fetch(GitFetcher, hlsdk_config())

    assert mock_run_command.commands == []


class DownloadHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/cut-off.zip":
            self.send_response(200)
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            self.wfile.write(b"400\r\nfonts")
            return
        if self.path not in self.server.files:
            self.send_error(404)
            return
        chunks, delay = self.server.files[self.path]
        self.send_response(200)
        self.send_header("Content-Length", str(sum(map(len, chunks))))
        self.end_headers()
        for chunk in chunks:
            try:
                self.wfile.write(chunk)
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                return
            time.sleep(delay)

    def log_message(self, *args):
        pass


@pytest.fixture
def download_server():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), DownloadHandler)
    server.files = {}
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def serve(server, path, chunks, delay=0.0):
    server.files[path] = (chunks, delay)
    return f"http://127.0.0.1:{server.server_address[1]}{path}"


def test_url_fetcher_downloads_the_archive(step_context, fetch, download_server):
    content = bytes(range(256)) * 800
    url = serve(download_server, "/dejavu-fonts-ttf-2.37.zip", [content[:100_000], content[100_000:]])

    fetch(UrlFetcherStep, url_config(url, hashlib.sha256(content).hexdigest()))

    download_dir = step_context.working_dir / "dejavu-fonts"
    assert (download_dir / "archive.tmp").read_bytes() == content


def test_url_fetcher_downloads_into_its_destination(step_context, fetch, download_server):
    url = serve(download_server, "/zlib-1.4.tar.gz", [b"zlib"])

    fetch(UrlFetcherStep, url_config(url, hashlib.sha256(b"zlib").hexdigest(),
                                     destination="thirdparty/downloads/zlib-1.4.tar.gz"))

    downloads = step_context.working_dir / "dejavu-fonts" / "thirdparty" / "downloads"
    assert [(path.name, path.read_bytes()) for path in downloads.iterdir()] == [("zlib-1.4.tar.gz", b"zlib")]


def test_url_fetcher_moves_on_to_the_next_mirror(step_context, fetch, download_server):
    missing = serve(download_server, "/missing.zip", [b"fonts"]).replace("missing", "gone")
    tampered = serve(download_server, "/tampered.zip", [b"tampered archive"])
    mirror = serve(download_server, "/mirror.zip", [b"fonts"])

    fetch(UrlFetcherStep, url_config(missing, hashlib.sha256(b"fonts").hexdigest(), mirrors=[tampered, mirror]))

    assert (step_context.working_dir / "dejavu-fonts" / "archive.tmp").read_bytes() == b"fonts"


def test_url_fetcher_moves_on_when_a_chunked_download_is_cut_off(step_context, fetch, download_server):
    mirror = serve(download_server, "/mirror.zip", [b"fonts"])
    cut_off = mirror.replace("mirror", "cut-off")

    fetch(UrlFetcherStep, url_config(cut_off, hashlib.sha256(b"fonts").hexdigest(), mirrors=[mirror]))

    assert (step_context.working_dir / "dejavu-fonts" / "archive.tmp").read_bytes() == b"fonts"


def test_url_fetcher_fails_when_every_link_fails(step_context, fetch, download_server):
    missing = serve(download_server, "/missing.zip", [b"fonts"]).replace("missing", "gone")
    tampered = serve(download_server, "/tampered.zip", [b"tampered archive"])

    with pytest.raises(RuntimeError, match="SHA-256 mismatch"):
        fetch(UrlFetcherStep, url_config(missing, hashlib.sha256(b"fonts").hexdigest(), mirrors=[tampered]))

    assert list((step_context.working_dir / "dejavu-fonts").iterdir()) == []


def test_url_fetcher_skips_a_file_it_already_has(step_context, fetch):
    archive = step_context.working_dir / "dejavu-fonts" / "archive.tmp"
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b"fonts")

    fetch(UrlFetcherStep, url_config("http://127.0.0.1:9/gone.zip", hashlib.sha256(b"fonts").hexdigest()))

    assert archive.read_bytes() == b"fonts"


def test_url_fetcher_replaces_a_file_with_the_wrong_checksum(step_context, fetch, download_server):
    archive = step_context.working_dir / "dejavu-fonts" / "archive.tmp"
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b"half downloaded")
    url = serve(download_server, "/fonts.zip", [b"fonts"])

    fetch(UrlFetcherStep, url_config(url, hashlib.sha256(b"fonts").hexdigest()))

    assert archive.read_bytes() == b"fonts"


def test_url_fetcher_does_not_publish_a_mismatched_archive(step_context, fetch, download_server):
    url = serve(download_server, "/tampered.zip", [b"tampered archive"])

    with pytest.raises(RuntimeError, match="SHA-256 mismatch"):
        fetch(UrlFetcherStep, url_config(url))

    assert list((step_context.working_dir / "dejavu-fonts").iterdir()) == []


@pytest.mark.parametrize("checksum", ["", "g" * 64])
def test_url_fetcher_requires_a_valid_checksum(fetch, mocker, checksum):
    urlopen = mocker.patch("urllib.request.urlopen")

    with pytest.raises(RuntimeError, match="64-character SHA-256 checksum"):
        fetch(UrlFetcherStep, url_config("https://example.com/fonts.zip", checksum))

    urlopen.assert_not_called()


def test_url_fetcher_stops_mid_download(step_context, fetch, download_server):
    url = serve(download_server, "/slow.zip", [b"x" * 64 * 1024] * 40, delay=0.05)
    threading.Timer(0.2, step_context.executor.stop).start()
    started = time.monotonic()

    with pytest.raises(RuntimeError, match="Execution stopped by user"):
        fetch(UrlFetcherStep, url_config(url))

    assert time.monotonic() - started < 1.5


def test_url_fetcher_names_the_file_it_could_not_download(fetch, download_server):
    url = serve(download_server, "/dejavu-fonts-ttf-2.37.zip", [b"zip"])

    with pytest.raises(RuntimeError, match="^Couldn't download archive.tmp: HTTP Error 404"):
        fetch(UrlFetcherStep, url_config(url.replace("2.37", "9.99")))


def test_url_fetcher_passes_a_timeout_for_stalled_connections(fetch, mocker):
    urlopen = mocker.patch("urllib.request.urlopen", side_effect=TimeoutError("timed out"))

    with pytest.raises(RuntimeError, match="timed out"):
        fetch(UrlFetcherStep, url_config("https://example.com/dejavu-fonts-ttf-2.37.zip"))

    assert 0 < urlopen.call_args.kwargs["timeout"] <= 60
