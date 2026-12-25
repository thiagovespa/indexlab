"""What happens when an index fails, and the two other kinds of index."""

import json
import os
import shutil
import time
from pathlib import Path

import pytest
from conftest import COMPILER, EXPERIMENT, INDEXES, REPOSITORY, index
from indexlab import datasets, fingerprint, measure
from indexlab.build import BuildFailed
from indexlab.build import home as indexlab_home
from indexlab.models import IndexIdentity, Origin, QuerySetResult

NUMBERS = {"results", "size_in_bytes", "build_ns", "peak_rss_bytes", "fingerprint"}


def plain(name: str = "plain", *flags: str, extra: str = "") -> str:
    command = ["cc", "-O2", "-shared", "-fPIC", "-I{include}", "-DVARIANT_{variant}"]
    command += [f'-DNAME="{name}"', *flags, "plain.c", "-o", "{output}"]
    arguments = ", ".join(f"'{argument}'" for argument in command)
    return (
        f'name = "{name}"\nsources = ["plain.c"]\nbuild_command = [{arguments}]\n'
        f'compiler = "my cc 1.2"\ncompiler_flags = "-O2 -shared"\n{extra}'
    )


UNCOUNTED = index("uncounted", "counters = false")


def write_experiment(folder: Path, entries: list[str], timeout: int = 60) -> None:
    shutil.copytree(INDEXES, folder, dirs_exist_ok=True)
    text = EXPERIMENT.format(compiler=COMPILER)
    text = text.replace("[run]", f"[run]\ntimeout_seconds = {timeout}")
    text += "".join(f"\n[[index]]\n{entry}\n" for entry in entries)
    (folder / "experiment.toml").write_text(text)


FAULTS = {
    "crash": ("crashed", "signal SIGSEGV"),
    "destroy": ("crashed", "signal SIGABRT"),
    "exit_0": ("crashed", "no result"),
    "exit_3": ("crashed", "exit code 3"),
    "killed": ("crashed", "killed, possibly by the system for lack of memory"),
    "internal": ("crashed", "error 4 from a query batch: lost my way\nin the \ufffd tree"),
    "timed_crash": ("crashed", "signal SIGSEGV"),
    "hang": ("timed_out", "limit of 2 seconds"),
    "largest_key": ("not_run", "unsupported_keys: cannot hold the largest 64-bit key"),
    "2 GB": ("not_run", "out_of_memory"),
    "typo": ("not_run", "invalid_param: unknown parameter 'falt'"),
}


@pytest.fixture(scope="module")
def mixed(command, tmp_path_factory):
    """One experiment with every outcome. The failing index comes before binary search."""
    folder = tmp_path_factory.mktemp("mixed")
    tables = [f'{{ fault = "{fault}" }}' for fault in list(FAULTS)[:7]]
    tables.append(f'{{ fault = "hang", pid_file = "{folder / "pids"}" }}')
    tables += ['{ fault = "largest_key" }', "{ allocate_bytes = 2000000000 }", '{ falt = "" }']
    entries = [
        index("fails", f"params = [{', '.join(tables)}]"),
        index("not_cpp"),
        'name = "broken_index"\nsources = ["broken_index.cpp"]',
        'name = "binary_search"',
        UNCOUNTED,
        plain(),
    ]
    write_experiment(folder, entries, timeout=2)
    shutil.copy(REPOSITORY / "examples" / "broken_index.cpp", folder)
    runs = [command("run", "experiment.toml", cwd=folder) for _ in range(2)]
    return folder, runs


def test_each_failure_has_its_outcome_and_reason(mixed):
    _, [run, _] = mixed
    assert run.code == 0, run.stderr
    pairs = run.summary["pairs"]
    failures = [pair for pair in pairs if pair["index"]["name"] == "fails"]
    seen = {
        fault: (pair["outcome"], pair["reason"])
        for fault, pair in zip(FAULTS, failures, strict=True)
    }
    assert seen == FAULTS
    # The counted process told the version before the timed one crashed.
    assert failures[list(FAULTS).index("timed_crash")]["index"]["version"] == "3.2.1"


def test_every_pair_has_a_row_and_the_run_continues(mixed):
    _, [run, _] = mixed
    pairs = run.summary["pairs"]
    assert len(pairs) == len(FAULTS) + 5
    outcomes = [pair["outcome"] for pair in pairs]
    assert set(outcomes) == {
        "passed", "wrong_answer", "crashed", "timed_out", "build_failed", "not_run",
    }  # fmt: skip
    assert outcomes[-5:] == ["build_failed", "wrong_answer", "passed", "passed", "passed"]
    # A passed pair has a row per query set, and any other pair one row.
    table = run.stdout.split("Cost of each index")[0].splitlines()
    assert len([line for line in table if line.startswith("point_20k")]) == outcomes.count("passed")
    failed = [line for line in table if line.startswith("- ")]
    assert len(failed) == len(pairs) - outcomes.count("passed")


def test_a_failed_pair_has_no_number(mixed):
    _, [run, _] = mixed
    for pair in run.summary["pairs"]:
        if pair["outcome"] != "passed":
            assert not NUMBERS & set(pair)
            last = pair["process_results"][-1:]
            for name in last:  # the file of the process agrees with the table
                result = json.loads((run.folder / name).read_text())
                assert result["outcome"] == pair["outcome"]
                assert not {"query_sets", "size_in_bytes"} & set(result)
    for line in run.stdout.splitlines():
        if line.startswith("- "):
            words = line.split()
            outcome = next(word for word in words if word in {p[0] for p in FAULTS.values()} | {
                "build_failed", "wrong_answer"})  # fmt: skip
            assert words[words.index(outcome) + 1 :][:4] == ["-"] * 4


def test_a_timeout_leaves_no_process(mixed):
    folder, _ = mixed
    pids = (folder / "pids").read_text().split()
    assert len(pids) == 4  # the index and its child, in two runs
    deadline = time.monotonic() + 5
    while running := [pid for pid in pids if is_running(pid)]:
        assert time.monotonic() < deadline, running
        time.sleep(0.05)


def is_running(pid: str) -> bool:
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def test_index_without_counters(mixed):
    _, [run, _] = mixed
    pair = run.pair("uncounted")
    assert pair["outcome"] == "passed"
    assert all("counters" not in result for result in pair["results"])
    assert [name.rsplit("_", 1)[1] for name in pair["process_results"]] == ["timed.json"]
    assert pair["node"]["bytes"] == 524288
    [row] = [line for line in run.stdout.splitlines() if line.startswith("point_20k  uncounted")]
    assert row.endswith("-  no counters")
    assert float(row.split()[5]) > 0


def test_index_in_plain_c_with_its_own_build(mixed):
    _, [run, _] = mixed
    pair = run.pair("plain")
    assert pair["outcome"] == "passed"
    assert (pair["origin"]["compiler"], pair["origin"]["compiler_flags"]) == (
        "my cc 1.2",
        "-O2 -shared",
    )
    assert pair["results"][0]["counters"]["key_comparisons"] > 16 * 20_000 * 0.9
    assert "plain has its own build: my cc 1.2, flags -O2 -shared\n" in run.stdout
    # The compiler of IndexLab stays the one of the header.
    [line] = [line for line in run.stdout.splitlines() if line.startswith("Compiler:")]
    assert "my cc" not in line
    assert "plain.c" in (run.folder / "logs" / "build_plain.log").read_text()


def test_fingerprints_repeat(mixed):
    _, [first, second] = mixed
    prints = [[pair.get("fingerprint") for pair in run.summary["pairs"]] for run in (first, second)]
    assert prints[0] == prints[1]
    for pair, value in zip(first.summary["pairs"], prints[0], strict=True):
        assert (value is not None) == (pair["outcome"] == "passed")
    assert len(set(prints[0]) - {None}) == 3
    assert first.summary["fingerprint"] == second.summary["fingerprint"]
    assert first.summary["fingerprint"] == fingerprint.of_run([p for p in prints[0] if p])
    assert first.summary["fingerprint"] in first.stdout


def test_unstable_counters_have_no_fingerprint(run_indexes):
    run = run_indexes(index("unstable"))
    assert run.pair("unstable")["outcome"] == "passed"
    assert "fingerprint" not in run.pair("unstable")
    assert "fingerprint" not in run.summary
    assert "Fingerprint" not in run.stdout


def test_fingerprint_matches_the_example_of_the_contract():
    text = (REPOSITORY / "docs" / "fingerprint.md").read_text()
    example = text.split("```json\n")[1].split("\n```")[0]
    data = json.loads(example)
    [query_set] = data["query_sets"]
    file = {key: query_set[key] for key in ("name", "version", "sha256")}
    environment = dict.fromkeys(("cpu_model", "governor", "transparent_huge_pages", "kernel"), "x")
    origin = Origin(
        indexlab_version=data["indexlab_version"],
        dataset=data["dataset"],
        query_sets=[file],
        compiler="any",
        compiler_flags="any",
        environment=environment | {"memory_bytes": 1},
        started_at="2026-12-24T00:00:00Z",
    )
    result = QuerySetResult(
        name=file["name"],
        count=1,
        counters=query_set["counters"],
        answers_sha256=query_set["answers_sha256"],
    )
    identity = IndexIdentity(**data["index"])
    assert fingerprint.pair_document(identity, origin, [result]) == example
    pair = "bab5a2a5df05f8b608ab9b95868068c6cd03cd460e16f659ea15d69eea1492b1"
    run = "77be3f3d3de5d7009e38b9af59b4865344fa514b382c9f60bc37f9c868098a15"
    assert fingerprint.of_pair(identity, origin, [result]) == pair
    assert fingerprint.of_run([pair]) == run
    assert pair in text and run in text


def test_memory_spent_on_small_nodes_and_memory_below_the_limit(run_indexes):
    tables = '{ fault = "leak" }, { allocate_bytes = 500000000 }'
    run = run_indexes(index("fails", f"params = [{tables}]"))
    leak, large = run.summary["pairs"]
    assert (leak["outcome"], leak["reason"]) == ("not_run", "out_of_memory")
    assert (large["outcome"], large["size_in_bytes"]) == ("passed", 500_000_000)


def test_a_signal_without_a_name_and_a_process_left_behind(run_indexes, tmp_path):
    pid_file = tmp_path / "pid"
    faults = f'{{ fault = "real_time_signal" }}, {{ fault = "orphan", pid_file = "{pid_file}" }}'
    run = run_indexes(index("fails", f"params = [{faults}]"))
    unnamed, orphan = run.summary["pairs"]
    assert (unnamed["outcome"], unnamed["reason"]) == ("crashed", "signal 35")
    assert (orphan["outcome"], orphan["reason"]) == ("crashed", "signal SIGABRT")
    assert not is_running(pid_file.read_text().strip())


@pytest.mark.parametrize(
    ("output", "reason"),
    [
        (
            "error[E0425]: no `x`\n --> a.rs\nerror: aborting due to 1 previous error",
            "error[E0425]: no `x`",
        ),
        ("a.cpp:1:2: error: bad\nninja: build stopped", "a.cpp:1:2: error: bad"),
        ("a.o: undefined reference to `f'\ncollect2: error: ld", "a.o: undefined reference to `f'"),
        ("first\nlast\n\n", "last"),
        ("", "no output"),
    ],
)
def test_reason_of_a_build_failure(output, reason):
    assert BuildFailed("x", output, Path("log")).reason == reason


def test_a_reason_of_two_lines_is_one_row(run_indexes):
    run = run_indexes(index("chatty"))
    pair = run.pair("chatty")
    assert (pair["outcome"], pair["reason"]) == ("not_run", "invalid_param: first\nsecond")
    [line] = [line for line in run.stdout.splitlines() if "chatty" in line]
    assert line.endswith("invalid_param: first second")
    assert "building" not in run.stdout


def test_build_failures_have_different_reasons(run_indexes):
    run = run_indexes(
        index("not_cpp"),
        plain("no_symbol", "-DMISSING_SYMBOL"),
        plain("other_abi", "-DABI_VERSION=2"),
        plain("other_variant", "-DWRONG_VARIANT"),
        plain("other_name", '-DREPORTED_NAME="surprise"'),
        plain("other_counter", '-DCOUNTER="steps"'),
        plain("no_command").replace("'cc'", "'no-such-compiler'"),
        plain("no_output").replace("'cc'", "'true'"),
        index("uncounted"),
        'name = "binary_search"',
    )
    *failed, last = run.summary["pairs"]
    expected = {
        "not_cpp": "error:",
        "no_symbol": "undefined symbol: nobody_defines_this",
        "other_abi": "plugin has ABI version 2, expected 1",
        "other_variant": "plugin is variant 0, expected 1",
        "other_name": "plugin is named 'surprise', but the experiment names it 'other_name'",
        "other_counter": "counter 'steps' does not start with 'other_counter_'",
        "no_command": "cannot start the build command",
        "no_output": "the build command left no",
        "uncounted": "needs `counters = false` in the experiment",
    }
    assert [pair["index"]["name"] for pair in failed] == list(expected)
    for pair in failed:
        assert pair["outcome"] == "build_failed"
        assert expected[pair["index"]["name"]] in pair["reason"]
        [row] = run.rows(pair["index"]["name"], "build_failed")
        assert row[0] == "-"
    assert last["outcome"] == "passed"
    assert "not_cpp.cpp" in (run.folder / "logs" / "build_not_cpp.log").read_text()


# These run in this process, to simulate the machine and the data files.


@pytest.fixture
def run_here(home, tmp_path, monkeypatch):
    def run(*entries: str):
        folder = tmp_path / "work"
        write_experiment(folder, list(entries))
        monkeypatch.chdir(folder)
        messages = []
        summary, _ = measure.run_experiment(Path("experiment.toml"), messages.append)
        return summary, messages

    monkeypatch.setenv("INDEXLAB_HOME", str(home))
    assert indexlab_home() == home
    return run


def test_too_little_memory(run_here, monkeypatch):
    monkeypatch.setattr(measure, "available_memory", lambda: 999_999_999)
    summary, messages = run_here('name = "binary_search"', index("demo"))
    for pair in summary.pairs:
        assert pair.outcome == "not_run"
        assert pair.reason.startswith("low_memory: needs 1.00 GB")
        assert pair.process_results == []
    warnings = [message for message in messages if message.startswith("Warning")]
    assert len(warnings) == 2
    assert "binary_search on small_65536 needs 1.00 GB of memory" in warnings[0]
    assert "demo on small_65536" in warnings[1]


def test_memory_that_runs_out_after_the_warning(run_here, monkeypatch):
    values = iter([1_000_000_000, 5, 5, 1_000_000_000])
    monkeypatch.setattr(measure, "available_memory", lambda: next(values))
    summary, messages = run_here('name = "binary_search"', index("demo"))
    # Two checks before the first measurement, then one at the start of each pair.
    assert [pair.outcome for pair in summary.pairs] == ["not_run", "passed"]
    [warning] = [i for i, message in enumerate(messages) if message.startswith("Warning: demo")]
    [start] = [i for i, message in enumerate(messages) if message.startswith("Measuring demo")]
    assert warning < start


def test_enough_memory(run_here, monkeypatch):
    monkeypatch.setattr(measure, "available_memory", lambda: 1_000_000_000)
    summary, messages = run_here('name = "binary_search"')
    assert summary.pairs[0].outcome == "passed"
    assert not [message for message in messages if "Warning" in message]


def test_memory_needed_grows_with_the_dataset(monkeypatch):
    small = datasets.load_catalog().dataset[0]
    large = small.model_copy(update={"key_count": 200_000_000})
    assert measure.memory_limit(small) == 1_000_000_000
    assert measure.memory_limit(large) == 8_000_000_000
    monkeypatch.setattr(measure, "available_memory", lambda: 7_999_999_999)
    assert measure.memory_shortage(large)
    monkeypatch.setattr(measure, "available_memory", lambda: 8_000_000_000)
    assert measure.memory_shortage(large) is None


@pytest.mark.parametrize("damage", ["missing", "changed"])
@pytest.mark.parametrize(
    ("file", "reason"),
    [
        ("keys.bin", "dataset_unavailable"),
        ("point_20k.bin", "query_set_unavailable"),
        ("range_10k.bin", "query_set_unavailable"),
    ],
)
def test_unusable_data(run_here, tmp_path, monkeypatch, file, reason, damage):
    folder = tmp_path / "small_65536"
    shutil.copytree(REPOSITORY / "catalog" / "small_65536", folder)
    monkeypatch.setattr(datasets, "dataset_folder", lambda entry: tmp_path / entry.name)
    if damage == "missing":
        (folder / file).unlink()
    else:
        data = bytearray((folder / file).read_bytes())
        data[-1] ^= 1
        (folder / file).write_bytes(data)
    summary, _ = run_here('name = "binary_search"', index("demo"))
    assert len(summary.pairs) == 2
    for pair in summary.pairs:
        assert pair.outcome == "not_run"
        assert pair.reason.startswith(f"{reason}: ") and file in pair.reason


def test_a_timeout_ends_the_whole_command(tmp_path):
    log = tmp_path / "log"
    command = ["sh", "-c", f"echo $$ > {tmp_path}/pid; sleep 60"]
    assert measure._run_runner(command, log, 1) is None
    assert not os.path.exists(f"/proc/{(tmp_path / 'pid').read_text().strip()}")
