"""`indexlab data`: the dataset `remote` holds the keys of `small_65536`, served over HTTP."""

import hashlib
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import check_answers
import pytest
from click.testing import CliRunner
from conftest import COMPILER, REPOSITORY
from indexlab import datasets, store
from indexlab.build import find_compiler
from indexlab.cli import main
from indexlab.datasets import load_catalog
from indexlab.measure import run_experiment

if sys.version_info >= (3, 14):
    from compression import zstd
else:
    from backports import zstd

SMALL = REPOSITORY / "catalog" / "small_65536"
KEYS = (SMALL / "keys.bin").read_bytes()
PAGE = "https://example.org/the-dataset-page"
FILES = ["keys.bin", "point_20k.bin", "range_10k.bin"]


class Server(HTTPServer):
    status, body, missing, requests = 200, zstd.compress(KEYS), 0, 0

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_port}/keys"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.requests += 1
        if self.server.status == 302 and self.path != "/status":
            self.send_response(302)
            self.send_header("Location", "/status")
            self.end_headers()
            return
        self.send_response(200 if self.server.status == 302 else self.server.status)
        self.send_header("Content-Length", str(len(self.server.body) + self.server.missing))
        self.end_headers()
        self.wfile.write(self.server.body)

    def log_message(self, *_):
        pass


@pytest.fixture
def server():
    server = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


class Data:
    """Runs `indexlab data` with a catalog of its own."""

    def __init__(self, catalog, folder):
        self.catalog = catalog
        self.folder = folder

    def __call__(self, *arguments):
        return CliRunner().invoke(main, ["data", *map(str, arguments)])

    def stored(self) -> dict[str, bytes]:
        return {p.name: p.read_bytes() for p in self.folder.glob("*") if p.name != "lock"}


@pytest.fixture
def data(server, home, tmp_path, monkeypatch) -> Data:
    catalog = load_catalog()
    remote = catalog.dataset[0].model_copy(
        update={
            "name": "remote",
            "source_url": server.url,
            "page_url": PAGE,
            "compression": "zstd",
            "upstream_md5": hashlib.md5(KEYS).hexdigest(),
        }
    )
    catalog.dataset.append(remote)
    catalog.query_set = [q.model_copy(update={"dataset": "remote"}) for q in catalog.query_set]
    for module in (datasets, store):
        monkeypatch.setattr(module, "load_catalog", lambda: catalog)
    monkeypatch.setattr(store, "find_compiler", lambda _: find_compiler(COMPILER))
    own_home = tmp_path / "home"
    own_home.mkdir()
    home.mkdir(exist_ok=True)
    (home / "build").mkdir(exist_ok=True)
    (own_home / "build").symlink_to(home / "build")
    monkeypatch.setenv("INDEXLAB_HOME", str(own_home))
    return Data(catalog, own_home / "datasets" / "remote-1")


EXPECTED = {name: (SMALL / name).read_bytes() for name in FILES}


def test_fetch_stores_the_dataset_and_its_query_sets(data, server):
    result = data("fetch", "remote")
    assert result.exit_code == 0, result.output
    assert data.stored() == EXPECTED
    assert data("fetch", "remote").exit_code == 0
    assert server.requests == 1  # nothing to download again

    (data.folder / "range_10k.bin").unlink()
    (data.folder / "keys.bin").write_bytes(KEYS[:-1])
    assert data("fetch", "remote").exit_code == 0
    assert data.stored() == EXPECTED and server.requests == 2


@pytest.mark.parametrize("compressed", [True, False])
def test_import_stores_the_same_files(data, server, tmp_path, compressed):
    file = tmp_path / "downloaded"
    file.write_bytes(server.body if compressed else KEYS)
    result = data("import", "remote", file)
    assert result.exit_code == 0, result.output
    assert data.stored() == EXPECTED
    assert file.read_bytes() == (server.body if compressed else KEYS)
    assert server.requests == 0


def flipped(content: bytes) -> bytes:
    return content[:-1] + bytes([content[-1] ^ 1])


@pytest.mark.parametrize("stored", [False, True])
@pytest.mark.parametrize(
    ("content", "why"),
    [
        (flipped(KEYS), "MD5"),
        (zstd.compress(flipped(KEYS)), "MD5"),
        (KEYS[:-8], "size is 524288"),
        (KEYS + KEYS[-8:], "size is more than 524296"),
        (b"", "size is 0"),
        (zstd.compress(KEYS)[:-1000], "ends too early"),
        (zstd.compress(KEYS)[:4] + b"\xff" * 1000, "damaged"),
    ],
)
def test_a_changed_file_is_not_stored(data, tmp_path, content, why, stored):
    file = tmp_path / "downloaded"
    if stored:
        file.write_bytes(KEYS)
        assert data("import", "remote", file).exit_code == 0
    file.write_bytes(content)
    result = data("import", "remote", file)
    assert result.exit_code == 1
    assert str(file) in result.stderr and why in result.stderr
    assert data.stored() == (EXPECTED if stored else {})


def test_a_changed_download_names_its_address(data, server):
    server.body = zstd.compress(flipped(KEYS))
    result = data("fetch", "remote")
    assert result.exit_code == 1 and f"{server.url}: it is not remote" in result.stderr
    assert data.stored() == {}


def test_both_checksums_of_the_catalog_count(data, server):
    data.catalog.dataset[-1].sha256 = "0" * 64
    result = data("fetch", "remote")
    assert result.exit_code == 1 and "SHA-256" in result.stderr
    assert data.stored() == {}


@pytest.mark.parametrize("compression", ["zstd", "none"])
@pytest.mark.parametrize("case", ["403", "503", "status page", "cut off", "no server"])
def test_a_refused_download_shows_the_way_out(data, server, case, compression):
    if compression == "none":
        data.catalog.dataset[-1].compression, server.body = "none", KEYS
    if case.isdigit():
        server.status = int(case)
    elif case == "status page":  # Dataverse sends every request there when it is down
        server.status, server.body = 302, b"<html>Service Temporarily Unavailable</html>"
    elif case == "cut off":
        server.body, server.missing = server.body[:-1000], 1000
    else:
        data.catalog.dataset[-1].source_url = "http://127.0.0.1:1/keys"
    result = data("fetch", "remote")
    assert result.exit_code == 1
    assert PAGE in result.stderr
    assert "indexlab data import remote <file>" in result.stderr
    assert result.stdout == "" and data.stored() == {}


def test_a_query_set_that_differs_is_not_stored(data):
    data.catalog.query_set[1].sha256 = "0" * 64
    result = data("fetch", "remote")
    assert result.exit_code == 1
    assert str(data.folder / "range_10k.bin") in result.stderr
    assert data.stored() == {name: EXPECTED[name] for name in FILES[:2]}


def test_a_generator_that_fails_gives_a_message(data):
    data.catalog.query_set[1].range_width = 100_000
    result = data("fetch", "remote")
    assert result.exit_code == 1 and "range_10k" in result.stderr
    assert "range width" in result.stderr


def test_what_an_interrupted_command_leaves_is_replaced(data):
    data.folder.mkdir(parents=True)
    for name in FILES:
        (data.folder / f"{name}.partial").write_bytes(KEYS + b"rest of a killed command")
    assert data("fetch", "remote").exit_code == 0
    assert data.stored() == EXPECTED


@pytest.mark.parametrize(
    ("name", "message"),
    [("small_65536", "ships with IndexLab"), ("nothing", "The catalog has: small_65536, remote")],
)
def test_other_names_are_refused(data, tmp_path, name, message):
    (tmp_path / "file").write_bytes(KEYS)
    for arguments in (["fetch", name], ["import", name, tmp_path / "file"]):
        result = data(*arguments)
        assert result.exit_code == 1 and message in result.stderr


def test_a_run_uses_the_stored_dataset(data, tmp_path, monkeypatch):
    path = tmp_path / "experiment.toml"
    path.write_text(f"""
schema_version = 1
name = "stored"
run = {{ compiler = "{COMPILER}", repeats = 1 }}
dataset = [{{ name = "remote", version = "1", query_sets = [
  {{ name = "point_20k", version = "1" }}, {{ name = "range_10k", version = "1" }}] }}]
index = [{{ name = "binary_search" }}]
""")
    monkeypatch.chdir(tmp_path)
    [pair] = run_experiment(path, lambda _: None)[0].pairs
    assert pair.outcome == "not_run" and pair.reason.startswith("dataset_unavailable")
    assert pair.reason.endswith("run: indexlab data fetch remote")
    assert data("fetch", "remote").exit_code == 0
    [pair] = run_experiment(path, lambda _: None)[0].pairs
    assert pair.outcome == "passed" and pair.dataset == "remote"


@pytest.mark.parametrize("name", ["point_20k", "range_10k"])
def test_the_separate_check_finds_a_wrong_answer(tmp_path, name):
    keys, copy = SMALL / "keys.bin", tmp_path / "set.bin"
    assert check_answers.check(str(keys), str(SMALL / f"{name}.bin"), 20_000) == []
    copy.write_bytes(flipped((SMALL / f"{name}.bin").read_bytes()))
    [problem] = check_answers.check(str(keys), str(copy), 20_000)
    assert "expected" in problem
