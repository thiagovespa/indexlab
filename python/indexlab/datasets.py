"""The catalog of datasets and query sets, and the files behind it."""

import hashlib
import subprocess
from dataclasses import dataclass
from pathlib import Path

from indexlab import resources
from indexlab.errors import IndexlabError
from indexlab.models import (
    Catalog,
    CatalogDataset,
    CatalogQuerySet,
    DatasetEntry,
    VersionedFile,
    load_toml,
)


@dataclass(frozen=True)
class QuerySetFile:
    entry: CatalogQuerySet
    path: Path


@dataclass(frozen=True)
class Dataset:
    entry: CatalogDataset
    path: Path
    query_sets: list[QuerySetFile]
    # Why the files cannot be used. None when all of them match the catalog.
    problem: str | None


def load_catalog() -> Catalog:
    return load_toml(Catalog, resources.root() / "catalog" / "catalog.toml")


def dataset_folder(entry: CatalogDataset) -> Path:
    """Beside the catalog for a dataset that ships with IndexLab, else in the user's folder."""
    if entry.source_url is None:
        return resources.root() / "catalog" / entry.name
    return resources.home() / "datasets" / f"{entry.name}-{entry.version}"


def query_set_path(folder: Path, entry: CatalogQuerySet) -> Path:
    return folder / f"{entry.name}.bin"


def versioned(entry: CatalogDataset | CatalogQuerySet) -> VersionedFile:
    return VersionedFile(name=entry.name, version=entry.version, sha256=entry.sha256)


def file_sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def open_dataset(wanted: DatasetEntry) -> Dataset:
    catalog = load_catalog()
    entry = _find(catalog.dataset, "dataset", wanted.name, wanted.version)
    folder = dataset_folder(entry)
    path = folder / "keys.bin"
    problem = _problem("dataset_unavailable", path, entry.sha256)
    of_dataset = [q for q in catalog.query_set if q.dataset == entry.name]
    query_sets = []
    for ref in wanted.query_sets:
        found = _find(of_dataset, f"query set of {entry.name}", ref.name, ref.version)
        file = QuerySetFile(found, query_set_path(folder, found))
        query_sets.append(file)
        problem = problem or _problem("query_set_unavailable", file.path, found.sha256)
    if problem and entry.source_url:
        problem += f". To get it, run: indexlab data fetch {entry.name}"
    return Dataset(entry, path, query_sets, problem)


def generate_query_set(generator: Path, entry: CatalogQuerySet, keys: Path, out: Path) -> None:
    command = [generator, "query-set", keys, entry.kind, entry.count, entry.seed]
    command += [entry.max_matches, entry.range_width or 1, out]
    result = subprocess.run(
        [str(part) for part in command], check=False, stderr=subprocess.PIPE, text=True
    )
    if result.returncode != 0:
        why = result.stderr.strip() or f"exit code {result.returncode}"
        raise IndexlabError(f"cannot generate query set {entry.name}: {why}")


def _find(entries, what: str, name: str, version: str):
    for entry in entries:
        if (entry.name, entry.version) == (name, version):
            return entry
    known = ", ".join(f"{entry.name} version {entry.version}" for entry in entries)
    raise IndexlabError(f"no {what} named {name}, version {version}. The catalog has: {known}")


def _problem(reason: str, path: Path, sha256: str) -> str | None:
    try:
        if file_sha256(path) == sha256:
            return None
        return f"{reason}: {path} does not match the checksum of the catalog"
    except OSError as error:
        return f"{reason}: cannot read {path}: {error.strerror}"
