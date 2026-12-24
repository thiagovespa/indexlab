"""Runs an experiment: one process per variant, then one outcome per pair."""

import os
import platform
import shutil
import statistics
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

from indexlab import __version__
from indexlab.build import (
    COMPILER_FLAGS,
    BuiltPlugin,
    Compiler,
    IndexSource,
    build_plugin,
    build_runner,
    find_compiler,
    find_source,
)
from indexlab.datasets import Dataset, open_dataset, versioned
from indexlab.errors import IndexlabError
from indexlab.models import (
    CounterDifference,
    Environment,
    Experiment,
    IndexIdentity,
    Job,
    JobParam,
    JobQuerySet,
    Origin,
    Pair,
    PairQuerySetResult,
    ProcessResult,
    Summary,
    Variant,
    load_toml,
    write_json,
)

# AD-13: what a process may use, keys included.
_MEMORY_BYTES_PER_KEY = 40
_MEMORY_MINIMUM = 1_000_000_000


@dataclass(frozen=True)
class BuiltIndex:
    source: IndexSource
    plugin: BuiltPlugin
    params: list[dict[str, str]]


@dataclass(frozen=True)
class BuiltExperiment:
    experiment: Experiment
    compiler: Compiler
    runner: Path
    indexes: list[BuiltIndex]


def build_experiment(path: Path, progress, run_folder: Path | None = None) -> BuiltExperiment:
    """Compiles everything. With a run folder, the run gets its own copy of each plugin."""
    experiment = load_toml(Experiment, path)
    sources = [find_source(entry, path.parent) for entry in experiment.index]
    compiler = find_compiler(experiment.run.compiler)
    progress(f"Compiler: {compiler.version}")
    progress("Building the runner")
    runner = build_runner(compiler)
    indexes = []
    for entry, source in zip(experiment.index, sources, strict=True):
        progress(f"Building {entry.name}")
        params = [{name: str(value) for name, value in table.items()} for table in entry.params]
        copy_to = run_folder / "plugins" / entry.name if run_folder else None
        plugin = build_plugin(source, compiler, copy_to)
        if find_source(entry, path.parent) != source:
            raise IndexlabError(
                f"the source of {entry.name} changed during the build. Run it again"
            )
        indexes.append(BuiltIndex(source, plugin, params))
    return BuiltExperiment(experiment, compiler, runner, indexes)


def run_experiment(path: Path, progress) -> tuple[Summary, Path]:
    """Measures every pair, and returns the summary and the folder that holds it."""
    experiment = load_toml(Experiment, path)
    datasets = [open_dataset(entry) for entry in experiment.dataset]
    cpu = _choose_cpu(experiment.run.cpu)
    folder = _create_run_folder(experiment.name)
    built = build_experiment(path, progress, folder)
    run = _Run(built, cpu, folder, progress)
    shutil.copyfile(path, run.folder / "experiment.toml")
    for index in built.indexes:
        shutil.copyfile(index.plugin.log, run.folder / "logs" / f"build_{index.source.name}.log")

    pairs = []
    for dataset in datasets:
        for index in built.indexes:
            for params in index.params:
                pairs.append(run.measure_pair(len(pairs) + 1, dataset, index, params))

    settings = built.experiment.run.model_copy(update={"compiler": built.compiler.path, "cpu": cpu})
    resolved = built.experiment.model_copy(update={"run": settings})
    summary = Summary(experiment=resolved, pairs=pairs)
    write_json(summary, run.folder / "summary.json")
    return summary, run.folder


@dataclass(frozen=True)
class _Run:
    built: BuiltExperiment
    cpu: int
    folder: Path
    progress: object

    def measure_pair(
        self, number: int, dataset: Dataset, index: BuiltIndex, params: dict[str, str]
    ) -> Pair:
        """Counted, counted again, then timed. Stops at the first process that does not pass."""
        self.progress(f"Measuring {index.source.name} on {dataset.entry.name}")
        results = {}
        for step, variant in (
            ("counted_1", "counted"),
            ("counted_2", "counted"),
            ("timed", "timed"),
        ):
            name = f"{number:03}_{index.source.name}_{step}"
            result = self._run_process(name, variant, dataset, index, params)
            results[f"results/{name}.json"] = result
            if result.outcome != "passed":
                break
        return combine(dataset.entry.name, results)

    def _run_process(
        self,
        name: str,
        variant: Variant,
        dataset: Dataset,
        index: BuiltIndex,
        params: dict[str, str],
    ) -> ProcessResult:
        settings = self.built.experiment.run
        counted = variant == "counted"
        limit = max(_MEMORY_BYTES_PER_KEY * dataset.entry.key_count, _MEMORY_MINIMUM)
        result_path = self.folder / "results" / f"{name}.json"
        job = Job(
            plugin_path=str(index.plugin.counted if counted else index.plugin.timed),
            dataset_path=str(dataset.path),
            dataset_sha256=dataset.entry.sha256,
            query_sets=[
                JobQuerySet(name=q.entry.name, path=str(q.path)) for q in dataset.query_sets
            ],
            index=IndexIdentity(
                name=index.source.name,
                implementation=index.source.implementation,
                source_sha256=index.source.sha256,
                params=params,
            ),
            memory_limit_bytes=limit - dataset.path.stat().st_size,
            variant=variant,
            params=[JobParam(name=key, value=value) for key, value in params.items()],
            repeats=1 if counted else settings.repeats,
            warmup_passes=0 if counted else settings.warmup_passes,
            cpu=self.cpu,
            result_path=str(result_path),
            origin=Origin(
                indexlab_version=__version__,
                dataset=versioned(dataset.entry),
                query_sets=[versioned(q.entry) for q in dataset.query_sets],
                compiler=self.built.compiler.version,
                compiler_flags=COMPILER_FLAGS,
                environment=_environment(self.cpu),
                started_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            ),
        )
        job_path = self.folder / "jobs" / f"{name}.json"
        write_json(job, job_path)
        log_path = self.folder / "logs" / f"{name}.log"
        failed = f"the {variant} run of {index.source.name} on {dataset.entry.name}"
        with log_path.open("w") as log:
            try:
                process = subprocess.run(
                    [self.built.runner, job_path],
                    stdin=subprocess.DEVNULL,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    timeout=settings.timeout_seconds,
                    check=False,
                )
            except subprocess.TimeoutExpired as error:
                raise IndexlabError(
                    f"{failed} took longer than {settings.timeout_seconds} seconds"
                ) from error
        if process.returncode != 0:
            _, _, reason = log_path.read_text("utf-8", "replace").rpartition("runner: ")
            reason = reason.strip() or "no message"
            raise IndexlabError(
                f"{failed} ended with code {process.returncode}: {reason}\nLog: {log_path}"
            )
        try:
            return ProcessResult.model_validate_json(result_path.read_bytes())
        except (OSError, ValidationError) as error:
            raise IndexlabError(f"{failed} left no valid result: {error}") from error


def combine(dataset: str, results: dict[str, ProcessResult]) -> Pair:
    """One outcome for a pair, from its process results by file name, in the order they ran."""
    processes = list(results.values())
    last = processes[-1]
    pair = Pair.model_construct(
        index=last.index,
        origin=last.origin,
        outcome=last.outcome,
        reason=last.reason,
        failing_query=last.failing_query,
        node=last.node,
        dataset=dataset,
        process_results=list(results),
    )
    if last.outcome == "passed":
        first, second, timed = processes
        differences = _counter_differences(first, second)
        pair.results = [
            PairQuerySetResult(
                query_set=time.name,
                median_pass_ns=round(statistics.median(time.pass_ns)),
                min_pass_ns=min(time.pass_ns),
                max_pass_ns=max(time.pass_ns),
                count=time.count,
                counters=None if differences else count.counters,
            )
            for time, count in zip(timed.query_sets, first.query_sets, strict=True)
        ]
        pair.size_in_bytes = timed.size_in_bytes
        pair.build_ns = timed.build_ns
        pair.peak_rss_bytes = timed.peak_rss_bytes
        pair.counters_withheld = differences or None
    return Pair.model_validate(pair.model_dump(exclude_none=True))


def _counter_differences(first: ProcessResult, second: ProcessResult) -> list[CounterDifference]:
    return [
        CounterDifference(query_set=a.name, counter=name, first=value, second=b.counters[name])
        for a, b in zip(first.query_sets, second.query_sets, strict=True)
        for name, value in a.counters.items()
        if value != b.counters[name]
    ]


def _choose_cpu(wanted: int | None) -> int:
    allowed = os.sched_getaffinity(0)
    if wanted is None:
        return max(allowed)
    if wanted not in allowed:
        raise IndexlabError(f"cannot pin to core {wanted}. This process may use {sorted(allowed)}")
    return wanted


def _create_run_folder(experiment: str) -> Path:
    base = Path.cwd() / "runs" / f"{experiment}-{datetime.now(UTC):%Y%m%dT%H%M%SZ}"
    folder, attempt = base, 1
    while True:
        try:
            folder.mkdir(parents=True)
            break
        except FileExistsError:
            attempt += 1
            folder = base.with_name(f"{base.name}-{attempt}")
    for name in ("jobs", "results", "logs"):
        (folder / name).mkdir()
    return folder


def _environment(cpu: int) -> Environment:
    def read(path: str) -> str:
        try:
            return Path(path).read_text("utf-8").strip()
        except OSError:
            return "unknown"

    model = "unknown"
    for line in read("/proc/cpuinfo").splitlines():
        if line.startswith("model name"):
            model = line.split(":", 1)[1].strip()
            break
    huge_pages = read("/sys/kernel/mm/transparent_hugepage/enabled")
    if "[" in huge_pages:  # "always [madvise] never"
        huge_pages = huge_pages.split("[")[1].split("]")[0]
    return Environment(
        cpu_model=model,
        memory_bytes=os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"),
        governor=read(f"/sys/devices/system/cpu/cpu{cpu}/cpufreq/scaling_governor"),
        transparent_huge_pages=huge_pages,
        kernel=platform.release(),
    )
