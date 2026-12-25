"""The file formats of IndexLab. `schemas/` is generated from these classes."""

import tomllib
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from indexlab.errors import IndexlabError

U64 = Annotated[int, Field(ge=0, le=2**64 - 1)]
Positive = Annotated[int, Field(ge=1, le=2**63 - 1)]
SnakeCase = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$")]
Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
SchemaVersion = Annotated[int, Field(ge=1, le=1)]
Variant = Literal["timed", "counted"]
Outcome = Literal["passed", "wrong_answer", "crashed", "timed_out", "build_failed", "not_run"]


class Model(BaseModel):
    """Strict on purpose: `true`, `1.0` and `"1"` are not the integer 1."""

    model_config = ConfigDict(strict=True, extra="forbid")


# Experiment


class QuerySetRef(Model):
    name: SnakeCase
    version: str


class DatasetEntry(Model):
    name: Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_]*$")]
    version: str
    query_sets: Annotated[list[QuerySetRef], Field(min_length=1)]


class IndexEntry(Model):
    name: SnakeCase
    sources: Annotated[list[str], Field(min_length=1)] | None = None
    counters: bool = True
    include_dirs: list[str] = []
    build_command: Annotated[list[str], Field(min_length=1)] | None = None
    compiler: str | None = None
    compiler_flags: str | None = None
    params: Annotated[list[dict[str, int | str]], Field(min_length=1)] = [{}]

    @model_validator(mode="after")
    def _build_command_is_stated(self):
        stated = {self.compiler is not None, self.compiler_flags is not None}
        if stated != {self.build_command is not None}:
            raise ValueError("build_command, compiler and compiler_flags go together")
        if self.build_command and not self.sources:
            raise ValueError("build_command needs sources, for the checksum of the index")
        return self


class RunSettings(Model):
    repeats: Positive = 5
    warmup_passes: U64 = 1
    timeout_seconds: Positive = 1800
    compiler: str | None = None
    cpu: Annotated[int, Field(ge=0)] | None = None


class Experiment(Model):
    schema_version: SchemaVersion
    name: SnakeCase
    run: RunSettings = RunSettings()
    dataset: Annotated[list[DatasetEntry], Field(min_length=1)]
    index: Annotated[list[IndexEntry], Field(min_length=1)]

    @model_validator(mode="after")
    def _names_are_unique(self):
        lists = [("index", self.index), ("dataset", self.dataset)]
        lists += [(f"query set of {d.name}", d.query_sets) for d in self.dataset]
        for what, entries in lists:
            names = [entry.name for entry in entries]
            for name in names:
                if names.count(name) > 1:
                    raise ValueError(f"{what} '{name}' is listed twice")
        return self


# Results


class IndexIdentity(Model):
    name: str
    implementation: Literal["indexlab", "original"]
    version: str | None = None
    source_sha256: Sha256
    params: dict[str, str]


class VersionedFile(Model):
    name: str
    version: str
    sha256: Sha256


class Environment(Model):
    cpu_model: str
    memory_bytes: U64
    governor: str
    transparent_huge_pages: str
    kernel: str


class Origin(Model):
    indexlab_version: str
    dataset: VersionedFile
    query_sets: list[VersionedFile]
    compiler: str
    compiler_flags: str
    environment: Environment
    started_at: Annotated[str, Field(pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")]


class JobQuerySet(Model):
    name: str
    path: str


class JobParam(Model):
    name: str
    value: str


class Job(Model):
    schema_version: SchemaVersion = 1
    plugin_path: str
    dataset_path: str
    dataset_sha256: Sha256
    query_sets: list[JobQuerySet]
    index: IndexIdentity
    memory_limit_bytes: U64
    variant: Variant
    params: list[JobParam]
    repeats: Positive
    warmup_passes: U64
    cpu: int
    result_path: str
    origin: Origin


class FailingQuery(Model):
    query_set: str
    query_index: U64
    query: list[U64]
    expected: list[U64]
    actual: list[U64]


class Node(Model):
    description: str
    bytes: U64


def _outcome_schema(numbers: list[str], required_when_passed: list[str]) -> dict:
    """INV-1 as JSON Schema: only `passed` carries numbers."""

    def outcome_is(*values: str) -> dict:
        return {"properties": {"outcome": {"enum": list(values)}}}

    # Optional fields may be null in the classes, but the files leave them out.
    def present(*names: str) -> dict:
        return {
            "required": list(names),
            "properties": {n: {"not": {"type": "null"}} for n in names},
        }

    versioned = {"properties": {"index": present("version")}}
    return {
        "allOf": [
            {
                "if": outcome_is("passed"),
                "then": {"allOf": [present(*required_when_passed), versioned]},
                "else": {"not": {"anyOf": [{"required": [name]} for name in numbers]}},
            },
            {
                "if": outcome_is("wrong_answer"),
                "then": {"allOf": [present("failing_query"), versioned]},
                "else": {"not": {"required": ["failing_query"]}},
            },
            {
                "if": outcome_is("passed", "wrong_answer"),
                "then": {"not": {"required": ["reason"]}},
                "else": present("reason"),
            },
        ]
    }


class _WithOutcome(Model):
    """Shared by a process result and a pair: which fields go with which outcome."""

    index: IndexIdentity
    origin: Origin
    outcome: Outcome
    reason: str | None = None
    failing_query: FailingQuery | None = None
    node: Node | None = None

    def _check_outcome(self, numbers: list[str], required_when_passed: list[str]) -> None:
        passed = self.outcome == "passed"
        for name in numbers:
            if not passed and getattr(self, name) is not None:
                raise ValueError(f"{name} is present although the outcome is {self.outcome}")
        for name in required_when_passed:
            if passed and getattr(self, name) is None:
                raise ValueError(f"{name} is missing although the outcome is passed")
        if (self.failing_query is not None) != (self.outcome == "wrong_answer"):
            raise ValueError("failing_query goes with the outcome wrong_answer, and only with it")
        answered = self.outcome in ("passed", "wrong_answer")
        if (self.reason is None) != answered:
            raise ValueError("reason goes with every outcome but passed and wrong_answer")
        if answered and self.index.version is None:
            raise ValueError("index.version is missing")


class QuerySetResult(Model):
    name: str
    count: Positive
    pass_ns: Annotated[list[U64], Field(min_length=1)] | None = None
    counters: dict[str, U64] | None = None
    answers_sha256: Sha256


_PROCESS_NUMBERS = ["size_in_bytes", "build_ns", "peak_rss_bytes", "query_sets"]
_PROCESS_REQUIRED = ["size_in_bytes", "peak_rss_bytes", "query_sets"]


class ProcessResult(_WithOutcome):
    model_config = ConfigDict(
        json_schema_extra=_outcome_schema(_PROCESS_NUMBERS, _PROCESS_REQUIRED)
    )

    schema_version: SchemaVersion
    variant: Variant
    size_in_bytes: U64 | None = None
    build_ns: U64 | None = None
    peak_rss_bytes: U64 | None = None
    cpu: int
    warmup_passes: U64
    query_sets: list[QuerySetResult] | None = None

    @model_validator(mode="after")
    def _check(self):
        self._check_outcome(_PROCESS_NUMBERS, _PROCESS_REQUIRED)
        timed = self.variant == "timed"
        if self.outcome == "passed" and timed != (self.build_ns is not None):
            raise ValueError("build_ns goes with the timed variant, and only with it")
        for result in self.query_sets or []:
            if timed != (result.pass_ns is not None) or timed == (result.counters is not None):
                raise ValueError("a timed run has pass_ns, and a counted run has counters")
        return self


class PairQuerySetResult(Model):
    query_set: str
    median_pass_ns: U64
    min_pass_ns: U64
    max_pass_ns: U64
    count: Positive
    counters: dict[str, U64] | None = None


class CounterDifference(Model):
    query_set: str
    counter: str
    first: U64
    second: U64


_PAIR_NUMBERS = ["results", "size_in_bytes", "build_ns", "peak_rss_bytes", "fingerprint"]
_PAIR_REQUIRED = ["results", "size_in_bytes", "build_ns", "peak_rss_bytes"]


class Pair(_WithOutcome):
    model_config = ConfigDict(json_schema_extra=_outcome_schema(_PAIR_NUMBERS, _PAIR_REQUIRED))

    dataset: str
    results: list[PairQuerySetResult] | None = None
    size_in_bytes: U64 | None = None
    build_ns: U64 | None = None
    peak_rss_bytes: U64 | None = None
    counters_withheld: list[CounterDifference] | None = None
    fingerprint: Sha256 | None = None
    process_results: list[str]

    @model_validator(mode="after")
    def _check(self):
        self._check_outcome(_PAIR_NUMBERS, _PAIR_REQUIRED)
        if self.counters_withheld and any(r.counters is not None for r in self.results or []):
            raise ValueError("counters are present although they are withheld")
        return self


class Summary(Model):
    schema_version: SchemaVersion = 1
    experiment: Experiment
    fingerprint: Sha256 | None = None
    pairs: list[Pair]


# Catalog


class CatalogDataset(Model):
    name: str
    version: str
    # The address of the file, and of the page where a person can download it. A dataset
    # without them ships with IndexLab.
    source_url: str | None = None
    page_url: str | None = None
    compression: Literal["none", "zstd"]
    upstream_md5: str | None = None
    sha256: Sha256
    key_count: Positive
    license: str
    derivation: str

    @model_validator(mode="after")
    def _source_has_a_page(self):
        if (self.source_url is None) != (self.page_url is None):
            raise ValueError("source_url and page_url go together")
        return self


class CatalogQuerySet(Model):
    name: str
    version: str
    dataset: str
    kind: Literal["point", "range"]
    count: Positive
    seed: U64
    max_matches: Positive
    range_width: Positive | None = None
    sha256: Sha256


class Catalog(Model):
    schema_version: SchemaVersion
    dataset: list[CatalogDataset]
    query_set: list[CatalogQuerySet]


# Files

# The published schemas, by file name in `schemas/`.
PUBLISHED = {
    "experiment": Experiment,
    "job": Job,
    "process_result": ProcessResult,
    "summary": Summary,
}


def load_toml[M: Model](model: type[M], path: Path) -> M:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        return model.model_validate(data)
    except OSError as error:
        raise IndexlabError(f"cannot read {path}: {error.strerror}") from error
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise IndexlabError(f"{path} is not valid TOML: {error}") from error
    except ValidationError as error:
        problems = [
            f"  {'.'.join(str(part) for part in problem['loc']) or 'file'}: {problem['msg']}"
            for problem in error.errors()
        ]
        raise IndexlabError("\n".join([f"{path} is not valid:", *problems])) from error


def write_json(model: Model, path: Path) -> None:
    """Writes the file whole or not at all. Fields without a value are left out."""
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(model.model_dump_json(indent=2, exclude_none=True) + "\n", "utf-8")
    temporary.replace(path)
