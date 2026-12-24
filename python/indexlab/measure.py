"""Runs an experiment: one process per variant, then one outcome per pair."""

import os
import platform
import shutil
import signal
import statistics
import subprocess
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

from indexlab import __version__, fingerprint
from indexlab.build import (
    COMPILER_FLAGS,
    BuildFailed,
    BuiltPlugin,
    Compiler,
    IndexSource,
    build_plugin,
    build_runner,
    find_compiler,
    find_source,
    run_build_command,
)
from indexlab.datasets import Dataset, open_dataset, versioned
from indexlab.errors import IndexlabError
from indexlab.models import (
    CatalogDataset,
    CounterDifference,
    Environment,
    Experiment,
    IndexEntry,
    IndexIdentity,
    Job,
    JobParam,
    JobQuerySet,
    Origin,
    Outcome,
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
    # What the report states: IndexLab's own, or those the experiment gives for a build command.
    compiler: str
    compiler_flags: str
    params: list[dict[str, str]]
    log: Path
    plugin: BuiltPlugin | None  # None when the build failed
    failure: str | None = None


@dataclass(frozen=True)
class BuiltExperiment:
    experiment: Experiment
    compiler: Compiler
    runner: Path
    indexes: list[BuiltIndex]


@dataclass(frozen=True)
class _PairPlan:
    dataset: Dataset
    index: BuiltIndex
    params: dict[str, str]

    @property
    def name(self) -> str:
        params = "".join(f" {name}={value}" for name, value in self.params.items())
        return f"{self.index.source.name}{params} on {self.dataset.entry.name}"

    @property
    def unusable(self) -> tuple[Outcome, str] | None:
        """The outcome of a pair that cannot run, whatever the memory of the machine."""
        if self.index.failure:
            return "build_failed", self.index.failure
        if self.dataset.problem:
            return "not_run", self.dataset.problem
        return None


def build_experiment(path: Path, progress, run_folder: Path | None = None) -> BuiltExperiment:
    """Compiles everything. With a run folder, the run gets its own copy of each plugin.

    An index that does not build is part of the result. A runner that does not build is an error.
    """
    experiment = load_toml(Experiment, path)
    folder = path.parent.absolute()
    sources = [find_source(entry, folder) for entry in experiment.index]
    compiler = find_compiler(experiment.run.compiler)
    progress(f"Compiler: {compiler.version}")
    progress("Building the runner")
    runner = build_runner(compiler)
    indexes = []
    for entry, source in zip(experiment.index, sources, strict=True):
        progress(f"Building {entry.name}")
        out = run_folder / "plugins" / entry.name if run_folder else None
        plugin, failure = None, None
        try:
            if entry.build_command:
                plugin = run_build_command(source, entry.build_command, folder, out)
            else:
                plugin = build_plugin(source, compiler, out)
            log = plugin.log
            if _source_changed(entry, folder, source):
                plugin, failure = None, "the source changed during the build"
        except BuildFailed as error:
            failure, log = error.reason, error.log
        if failure:
            progress(f"{entry.name} does not build: {failure}\nLog: {log}")
        indexes.append(
            BuiltIndex(
                source=source,
                compiler=entry.compiler or compiler.version,
                compiler_flags=COMPILER_FLAGS
                if entry.build_command is None
                else entry.compiler_flags,
                params=[{name: str(value) for name, value in t.items()} for t in entry.params],
                log=log,
                plugin=plugin,
                failure=failure,
            )
        )
    return BuiltExperiment(experiment, compiler, runner, indexes)


def _source_changed(entry: IndexEntry, folder: Path, source: IndexSource) -> bool:
    try:
        return find_source(entry, folder) != source
    except (IndexlabError, OSError):  # a file is gone
        return True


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
        shutil.copyfile(index.log, run.folder / "logs" / f"build_{index.source.name}.log")

    plans = [
        _PairPlan(dataset, index, params)
        for dataset in datasets
        for index in built.indexes
        for params in index.params
    ]
    for plan in plans:
        shortage = None if plan.unusable else memory_shortage(plan.dataset.entry)
        if shortage:
            progress(f"Warning: {plan.name} {shortage}. It will not run unless memory is freed.")
    pairs = [run.measure_pair(number, plan) for number, plan in enumerate(plans, start=1)]

    settings = built.experiment.run.model_copy(update={"compiler": built.compiler.path, "cpu": cpu})
    resolved = built.experiment.model_copy(update={"run": settings})
    fingerprints = [pair.fingerprint for pair in pairs if pair.fingerprint]
    summary = Summary(
        experiment=resolved,
        fingerprint=fingerprint.of_run(fingerprints) if fingerprints else None,
        pairs=pairs,
    )
    write_json(summary, run.folder / "summary.json")
    return summary, run.folder


def memory_limit(dataset: CatalogDataset) -> int:
    """AD-13: what one process may use, the keys included."""
    return max(_MEMORY_BYTES_PER_KEY * dataset.key_count, _MEMORY_MINIMUM)


def memory_shortage(dataset: CatalogDataset) -> str | None:
    needed, available = memory_limit(dataset), available_memory()
    if available >= needed:
        return None
    return f"needs {needed / 1e9:.2f} GB of memory, and {available / 1e9:.2f} GB is available"


def available_memory() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise IndexlabError("no MemAvailable in /proc/meminfo")


@dataclass(frozen=True)
class _Run:
    built: BuiltExperiment
    cpu: int
    folder: Path
    progress: object

    def measure_pair(self, number: int, plan: _PairPlan) -> Pair:
        """Counted, counted again, then timed. Stops at the first process that does not pass.

        An index without counters has the timed process only.
        """
        unusable = plan.unusable
        if unusable is None and (shortage := memory_shortage(plan.dataset.entry)):
            unusable = "not_run", f"low_memory: {shortage}"
        if unusable:
            outcome, reason = unusable
            return Pair(
                index=self._identity(plan),
                origin=self._origin(plan),
                outcome=outcome,
                reason=reason,
                dataset=plan.dataset.entry.name,
                process_results=[],
            )

        self.progress(f"Measuring {plan.name}")
        steps = [("counted_1", "counted"), ("counted_2", "counted"), ("timed", "timed")]
        results = {}
        for step, variant in steps if plan.index.source.counters else steps[-1:]:
            name = f"{number:03}_{plan.index.source.name}_{step}"
            result = self._run_process(name, variant, plan)
            results[f"results/{name}.json"] = result
            if result.outcome != "passed":
                break
        return combine(plan.dataset.entry.name, results)

    def _identity(self, plan: _PairPlan) -> IndexIdentity:
        source = plan.index.source
        return IndexIdentity(
            name=source.name,
            implementation=source.implementation,
            source_sha256=source.sha256,
            params=plan.params,
        )

    def _origin(self, plan: _PairPlan) -> Origin:
        return Origin(
            indexlab_version=__version__,
            dataset=versioned(plan.dataset.entry),
            query_sets=[versioned(q.entry) for q in plan.dataset.query_sets],
            compiler=plan.index.compiler,
            compiler_flags=plan.index.compiler_flags,
            environment=_environment(self.cpu),
            started_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )

    def _run_process(self, name: str, variant: Variant, plan: _PairPlan) -> ProcessResult:
        settings = self.built.experiment.run
        dataset, plugin = plan.dataset, plan.index.plugin
        counted = variant == "counted"
        result_path = self.folder / "results" / f"{name}.json"
        job = Job(
            plugin_path=str(plugin.counted if counted else plugin.timed),
            dataset_path=str(dataset.path),
            dataset_sha256=dataset.entry.sha256,
            query_sets=[
                JobQuerySet(name=q.entry.name, path=str(q.path)) for q in dataset.query_sets
            ],
            index=self._identity(plan),
            # The runner maps the key file, and its limit does not cover mapped files.
            memory_limit_bytes=memory_limit(dataset.entry) - 8 * (dataset.entry.key_count + 1),
            variant=variant,
            params=[JobParam(name=key, value=value) for key, value in plan.params.items()],
            repeats=1 if counted else settings.repeats,
            warmup_passes=0 if counted else settings.warmup_passes,
            cpu=self.cpu,
            result_path=str(result_path),
            origin=self._origin(plan),
        )
        job_path = self.folder / "jobs" / f"{name}.json"
        write_json(job, job_path)
        log_path = self.folder / "logs" / f"{name}.log"
        code = _run_runner(
            [str(self.built.runner), str(job_path)], log_path, settings.timeout_seconds
        )
        if code == 0:
            try:
                return ProcessResult.model_validate_json(result_path.read_bytes())
            except (OSError, ValidationError):
                pass  # no result, for example because the index called exit
        if code is None:
            outcome, reason = "timed_out", f"limit of {settings.timeout_seconds} seconds"
        else:
            outcome, reason = "crashed", _crash_reason(code, log_path)
        result = ProcessResult(
            schema_version=1,
            variant=variant,
            outcome=outcome,
            reason=reason,
            index=job.index,
            cpu=job.cpu,
            warmup_passes=job.warmup_passes,
            origin=job.origin,
        )
        write_json(result, result_path)
        return result


def _run_runner(command: list[str], log_path: Path, timeout: int) -> int | None:
    """The exit code, or None after a timeout. No process of the index outlives this call."""
    with log_path.open("w") as log:
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            process_group=0,
        )
        try:
            return process.wait(timeout)
        except subprocess.TimeoutExpired:
            return None
        finally:
            # After a timeout or Ctrl-C this ends the runner. After any end it also ends the
            # processes the index left behind, which would disturb the next measurement.
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            process.wait()


def _crash_reason(code: int, log_path: Path) -> str:
    if code == -signal.SIGKILL:
        return "killed, possibly by the system for lack of memory"
    if code < 0:
        named = {known.value: known.name for known in signal.Signals}
        return f"signal {named.get(-code, -code)}"
    if code == 0:
        return "no result"
    _, marker, message = log_path.read_text("utf-8", "replace").rpartition("runner: ")
    return f"exit code {code}: {message.strip()}" if marker else f"exit code {code}"


def combine(dataset: str, results: dict[str, ProcessResult]) -> Pair:
    """One outcome for a pair, from its process results by file name, in the order they ran."""
    processes = list(results.values())
    last = processes[-1]
    # A process that crashes cannot tell its version, but an earlier one may have.
    version = next((p.index.version for p in processes if p.index.version is not None), None)
    index = last.index.model_copy(update={"version": version})
    pair = Pair.model_construct(
        index=index,
        origin=last.origin,
        outcome=last.outcome,
        reason=last.reason,
        failing_query=last.failing_query,
        node=last.node,
        dataset=dataset,
        process_results=list(results),
    )
    if last.outcome == "passed":
        *counted, timed = processes
        differences = _counter_differences(*counted) if counted else []
        counters = (
            {result.name: result.counters for result in counted[0].query_sets} if counted else {}
        )
        pair.results = [
            PairQuerySetResult(
                query_set=time.name,
                median_pass_ns=round(statistics.median(time.pass_ns)),
                min_pass_ns=min(time.pass_ns),
                max_pass_ns=max(time.pass_ns),
                count=time.count,
                counters=None if differences else counters.get(time.name),
            )
            for time in timed.query_sets
        ]
        pair.size_in_bytes = timed.size_in_bytes
        pair.build_ns = timed.build_ns
        pair.peak_rss_bytes = timed.peak_rss_bytes
        pair.counters_withheld = differences or None
        if not differences:
            answered = counted[0] if counted else timed
            pair.fingerprint = fingerprint.of_pair(index, timed.origin, answered.query_sets)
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
