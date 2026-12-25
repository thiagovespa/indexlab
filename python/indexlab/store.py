"""Stores the datasets that do not ship with IndexLab, and generates their query sets.

A file gets its final name only after its checksum matches, so whatever stops a command
half-way leaves nothing that a run would use.
"""

import fcntl
import hashlib
import http.client
import sys
import urllib.request
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO

from indexlab.build import build_generator, find_compiler
from indexlab.datasets import (
    dataset_folder,
    file_sha256,
    generate_query_set,
    load_catalog,
    query_set_path,
)
from indexlab.errors import IndexlabError
from indexlab.models import CatalogDataset

if sys.version_info >= (3, 14):
    from compression import zstd
else:
    from backports import zstd

_CHUNK_BYTES = 1 << 20
_PROGRESS_BYTES = 200_000_000
_SILENCE_SECONDS = 60  # a server that sends nothing for this long is given up
_ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"

Progress = Callable[[str], None]


class _BadSource(Exception):
    """The source cannot be read to its end, or is not the dataset of the catalog."""


def fetch_dataset(name: str, progress: Progress) -> Path:
    """Downloads a dataset, unless it is stored already. Returns its folder."""
    entry = _find(name)
    generator = _generator(progress)
    with _locked_folder(entry) as folder:
        if _matches(folder / "keys.bin", entry.sha256):
            progress(f"{entry.name} is already stored")
        else:
            progress(f"Downloading {entry.source_url}")
            try:
                with _open_url(entry.source_url) as response:
                    chunks = _chunks(response, entry.compression == "zstd")
                    _store_keys(entry, chunks, folder, progress)
            except _BadSource as error:
                raise IndexlabError(
                    f"cannot store {entry.source_url}: {error}\n"
                    f"Download the file in a browser, from {entry.page_url}\n"
                    f"Then run: indexlab data import {entry.name} <file>"
                ) from error
        _store_query_sets(entry, generator, folder, progress)
    return folder


def import_dataset(name: str, file: Path, progress: Progress) -> Path:
    """Stores a dataset from a file, compressed as in the source or not. Returns its folder."""
    entry = _find(name)
    with file.open("rb") as source:
        compressed = entry.compression == "zstd" and source.read(4) == _ZSTD_MAGIC
        source.seek(0)
        generator = _generator(progress)
        with _locked_folder(entry) as folder:
            progress(f"Reading {file}")
            try:
                _store_keys(entry, _chunks(source, compressed), folder, progress)
            except _BadSource as error:
                raise IndexlabError(f"cannot store {file}: {error}") from error
            _store_query_sets(entry, generator, folder, progress)
    return folder


def _find(name: str) -> CatalogDataset:
    datasets = load_catalog().dataset
    versions = [entry for entry in datasets if entry.name == name]
    if not versions:
        known = ", ".join(dict.fromkeys(entry.name for entry in datasets))
        raise IndexlabError(f"no dataset named {name}. The catalog has: {known}")
    if versions[-1].source_url is None:
        raise IndexlabError(f"{name} ships with IndexLab, so there is nothing to get")
    return versions[-1]


def _generator(progress: Progress) -> Path:
    # Before the download, so that a missing compiler does not come up after it.
    progress("Building the query generator")
    return build_generator(find_compiler(None))


@contextmanager
def _locked_folder(entry: CatalogDataset) -> Iterator[Path]:
    """The folder of a dataset, for one command at a time."""
    folder = dataset_folder(entry)
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield folder


@contextmanager
def _partial(path: Path) -> Iterator[Path]:
    """Another name for a file that is not checked yet. The caller renames it at the end."""
    partial = path.with_name(path.name + ".partial")
    try:
        yield partial
    finally:
        partial.unlink(missing_ok=True)


def _open_url(url: str):
    try:
        return urllib.request.urlopen(url, timeout=_SILENCE_SECONDS)
    except (OSError, http.client.HTTPException) as error:
        raise _BadSource(error) from error


def _chunks(source: BinaryIO, compressed: bool) -> Iterator[bytes]:
    reader = zstd.ZstdFile(source) if compressed else source
    while True:
        try:
            chunk = reader.read(_CHUNK_BYTES)
        except zstd.ZstdError as error:
            raise _BadSource("the data is not a zstd file, or is damaged") from error
        except EOFError as error:
            raise _BadSource("the data ends too early") from error
        except (OSError, http.client.HTTPException) as error:
            raise _BadSource(error) from error
        if not chunk:
            return
        yield chunk


def _store_keys(
    entry: CatalogDataset, chunks: Iterator[bytes], folder: Path, progress: Progress
) -> None:
    size = 8 * (entry.key_count + 1)  # the count, then the keys
    sha256, md5 = hashlib.sha256(), hashlib.md5(usedforsecurity=False)
    written = 0
    with _partial(folder / "keys.bin") as partial:
        with partial.open("wb") as file:
            for chunk in chunks:
                before, written = written, written + len(chunk)
                if written > size:
                    break
                for checksum in (sha256, md5):
                    checksum.update(chunk)
                file.write(chunk)
                if before // _PROGRESS_BYTES != written // _PROGRESS_BYTES:
                    progress(f"  {written / 1e6:,.0f} of {size / 1e6:,.0f} MB")
        checks = [
            ("size", f"more than {size}" if written > size else str(written), str(size)),
            ("MD5", md5.hexdigest(), entry.upstream_md5 or md5.hexdigest()),
            ("SHA-256", sha256.hexdigest(), entry.sha256),
        ]
        for what, actual, expected in checks:
            if actual != expected:
                raise _BadSource(
                    f"it is not {entry.name} version {entry.version}: "
                    f"its {what} is {actual}, and the catalog has {expected}"
                )
        partial.replace(folder / "keys.bin")


def _store_query_sets(
    dataset: CatalogDataset, generator: Path, folder: Path, progress: Progress
) -> None:
    for entry in load_catalog().query_set:
        path = query_set_path(folder, entry)
        if entry.dataset != dataset.name or _matches(path, entry.sha256):
            continue
        progress(f"Generating {entry.name}")
        with _partial(path) as partial:
            generate_query_set(generator, entry, folder / "keys.bin", partial)
            actual = file_sha256(partial)
            if actual != entry.sha256:
                raise IndexlabError(
                    f"{path} was not stored: the generated file has SHA-256 {actual}, "
                    f"and the catalog has {entry.sha256}"
                )
            partial.replace(path)


def _matches(path: Path, sha256: str) -> bool:
    return path.is_file() and file_sha256(path) == sha256
