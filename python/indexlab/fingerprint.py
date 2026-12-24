"""Fingerprints, version 1. `docs/fingerprint.md` is their definition."""

import hashlib
import json

from indexlab.models import IndexIdentity, Origin, QuerySetResult

_VERSION = 1


def pair_document(index: IndexIdentity, origin: Origin, results: list[QuerySetResult]) -> str:
    """The canonical JSON of a passed pair. `results` has no counters when the index has none."""
    files = {file.name: file for file in origin.query_sets}
    query_sets = []
    for result in sorted(results, key=lambda result: result.name):
        query_set = files[result.name].model_dump() | {"answers_sha256": result.answers_sha256}
        if result.counters is not None:
            query_set["counters"] = result.counters
        query_sets.append(query_set)
    document = {
        "fingerprint_version": _VERSION,
        "indexlab_version": origin.indexlab_version,
        "index": index.model_dump(),
        "dataset": origin.dataset.model_dump(),
        "query_sets": query_sets,
    }
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def of_pair(index: IndexIdentity, origin: Origin, results: list[QuerySetResult]) -> str:
    return hashlib.sha256(pair_document(index, origin, results).encode()).hexdigest()


def of_run(pair_fingerprints: list[str]) -> str:
    return hashlib.sha256("\n".join(sorted(pair_fingerprints)).encode()).hexdigest()
