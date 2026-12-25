"""The command, from an experiment file to the table."""

import hashlib
import json
import re
import shutil
import subprocess
import tomllib
from datetime import UTC, datetime
from pathlib import Path

import jsonschema
import pytest
from conftest import COMPILER, INDEXES, REPOSITORY, Run, index
from indexlab.build import baselines as shipped_baselines
from indexlab.measure import build_experiment

SMALL = REPOSITORY / "catalog" / "small_65536"
AD6_FLAGS = ["-O3", "-march=x86-64-v3", "-ffp-contract=off"]


def validate(name: str, document: dict) -> None:
    schema = json.loads((REPOSITORY / "schemas" / f"{name}.schema.json").read_text())
    jsonschema.Draft202012Validator(schema).validate(document)


def test_example_index_and_binary_search_pass(examples):
    assert examples.pair("my_index")["outcome"] == "passed"
    assert examples.pair("my_index")["index"]["implementation"] == "original"
    assert examples.pair("binary_search")["index"]["implementation"] == "indexlab"
    # One row per query set, then one row in the table of costs.
    assert len(examples.rows("my_index", "passed")) == 2
    assert len(examples.rows("my_index")) == 3


@pytest.fixture(scope="session")
def baselines(run_indexes) -> Run:
    """Every shipped baseline, with the parameters of the golden counters."""
    nodes = "params = [{ node_bytes = 256 }, { node_bytes = 4096 }]"
    return run_indexes('name = "binary_search"', f'name = "btree"\n{nodes}')


def by_path(counters: dict) -> dict[str, int]:
    """Every value under its index, query set and counter name."""
    return {
        f"{index}, {query_set}, {counter}": value
        for index, query_sets in counters.items()
        for query_set, named in query_sets.items()
        for counter, value in named.items()
    }


def test_baselines_match_the_golden_counters(baselines):
    golden = tomllib.loads((SMALL / "golden_counters.toml").read_text())
    assert {name.split()[0] for name in golden} == set(shipped_baselines())
    measured = {}
    for pair in baselines.summary["pairs"]:
        assert pair["outcome"] == "passed"
        params = [f"{name}={value}" for name, value in pair["index"]["params"].items()]
        name = " ".join([pair["index"]["name"], *params])
        measured[name] = {r["query_set"]: r["counters"] for r in pair["results"]}
    golden, measured = by_path(golden), by_path(measured)
    differences = [
        f"{path}: golden {golden.get(path)}, measured {measured.get(path)}"
        for path in sorted(golden | measured)
        if golden.get(path) != measured.get(path)
    ]
    assert not differences, "\n".join(differences)
    assert "17" in baselines.rows("point_20k", "binary_search")[0]


def test_btree_has_one_row_per_node_size(baselines):
    for node_bytes, visits in (("256", "4"), ("4096", "2")):
        params = f"node_bytes={node_bytes}"
        [row] = baselines.rows("point_20k", "btree", params)
        assert row[-1] == f"node_accesses={visits}"
        assert len(baselines.rows("range_10k", "btree", params)) == 1
        [pair] = [
            p
            for p in baselines.summary["pairs"]
            if p["index"]["params"] == {"node_bytes": node_bytes}
        ]
        assert pair["size_in_bytes"] >= 524_288  # its own copy of every key
        size = f"{int(node_bytes):,} bytes"
        node = f"Node of btree {params}: one leaf or inner node of the tree, {size}."
        assert baselines.stdout.count(node) == 1


def test_only_the_btree_brings_its_statement(baselines, examples):
    statement = "The leaves of btree store no position per key."
    assert baselines.stdout.count(statement) == 1
    assert statement not in examples.stdout and "Node of" not in examples.stdout


def test_btree_refuses_other_node_sizes(run_indexes):
    sizes = [0, 32, 100, 131072]
    params = ", ".join(f"{{ node_bytes = {size} }}" for size in sizes)
    run = run_indexes(f'name = "btree"\nparams = [{params}]')
    for size, pair in zip(sizes, run.summary["pairs"], strict=True):
        assert pair["outcome"] == "not_run"
        assert pair["reason"].startswith("invalid_param: node_bytes must be a power of two")
        assert pair["reason"].endswith(f"not {size}")


def test_example_index_matches_a_count_made_by_hand(examples):
    # 256 blocks of 256 keys: 9 comparisons among the blocks and 9 inside one.
    # 6 of the 10,000 ranges end at the largest key and search once.
    points, ranges = examples.pair("my_index")["results"]
    assert points["counters"] == {"key_comparisons": 20_000 * 18}
    assert ranges["counters"] == {"key_comparisons": 10_000 * 36 - 6 * 18}
    assert examples.pair("my_index")["size_in_bytes"] == 256 * 8


def test_each_query_set_has_its_own_result(examples):
    for name in ("my_index", "binary_search"):
        assert [(r["query_set"], r["count"]) for r in examples.pair(name)["results"]] == [
            ("point_20k", 20_000),
            ("range_10k", 10_000),
        ]
        assert examples.rows("point_20k", name) and examples.rows("range_10k", name)


def test_broken_index_shows_the_query_and_no_number(examples):
    pair = examples.pair("broken_index")
    assert pair["outcome"] == "wrong_answer"
    for number in ("results", "size_in_bytes", "build_ns", "peak_rss_bytes"):
        assert number not in pair
    failing = pair["failing_query"]
    [key], [expected], [actual] = failing["query"], failing["expected"], failing["actual"]

    words = (SMALL / "keys.bin").read_bytes()
    keys = [int.from_bytes(words[i : i + 8], "little") for i in range(8, len(words), 8)]
    assert expected == keys.index(key)
    assert actual == expected + keys.count(key) - 1 != expected

    [row] = [line for line in examples.stdout.splitlines() if "broken_index" in line]
    assert row.split()[:9] == ["-", "broken_index", "1.0.0", "-", "wrong_answer", *"----"]
    assert f"point_20k query {failing['query_index']} (key {key})" in row
    assert f"expected position {expected}, got position {actual}" in row


def test_table_states_its_limits(examples):
    assert "Queries are independent" in examples.stdout
    assert "It covers no scan" in examples.stdout


def test_files_match_the_published_schemas(examples):
    validate("summary", examples.summary)
    results = list((examples.folder / "results").iterdir())
    assert len(results) == 3 + 3 + 1
    for path in results:
        validate("process_result", json.loads(path.read_text()))
    for path in (examples.folder / "jobs").iterdir():
        validate("job", json.loads(path.read_text()))
    validate("experiment", tomllib.loads((examples.folder / "experiment.toml").read_text()))


def test_origin_matches_the_real_files(examples):
    def sha256(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    result = examples.process("my_index", "timed")
    origin = result["origin"]
    assert origin["dataset"] == {
        "name": "small_65536",
        "version": "1",
        "sha256": sha256(SMALL / "keys.bin"),
    }
    assert origin["query_sets"] == [
        {"name": name, "version": "1", "sha256": sha256(SMALL / f"{name}.bin")}
        for name in ("point_20k", "range_10k")
    ]
    version = subprocess.run(
        [COMPILER, "--version"], check=True, capture_output=True, text=True
    ).stdout
    assert origin["compiler"] == version.splitlines()[0]
    project = tomllib.loads((REPOSITORY / "pyproject.toml").read_text())["project"]
    assert origin["indexlab_version"] == project["version"]
    started = datetime.strptime(origin["started_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    assert 0 <= (datetime.now(UTC) - started).total_seconds() < 3600
    assert set(origin["environment"]) == {
        "cpu_model", "memory_bytes", "governor", "transparent_huge_pages", "kernel",
    }  # fmt: skip

    line = f"{sha256(REPOSITORY / 'examples' / 'my_index.cpp')} my_index.cpp\n"
    assert result["index"]["source_sha256"] == hashlib.sha256(line.encode()).hexdigest()
    folder = REPOSITORY / "baselines" / "binary_search"
    lines = "".join(f"{sha256(folder / n)} {n}\n" for n in ("binary_search.cpp", "manifest.toml"))
    baseline = examples.pair("binary_search")["index"]
    assert baseline["source_sha256"] == hashlib.sha256(lines.encode()).hexdigest()
    assert baseline["version"] == "1.0.0"

    # The answers of a passed run are the ground truth at the end of the query set file.
    answers = (SMALL / "point_20k.bin").read_bytes()[56 + 20_000 * 8 :]
    assert result["query_sets"][0]["answers_sha256"] == hashlib.sha256(answers).hexdigest()


@pytest.mark.parametrize("compiler", ["g++", "clang++"])
def test_every_index_gets_the_same_compiler_and_flags(run_indexes, compiler):
    if shutil.which(compiler) is None:
        pytest.skip(f"no {compiler}")
    # Flags of the environment must not reach the build unseen.
    run = run_indexes(
        'name = "binary_search"', index("demo"), compiler=compiler,
        CXXFLAGS="-O0", LDFLAGS="-Wl,-z,now",
    )  # fmt: skip
    commands = set()
    for name in ("binary_search", "demo"):
        log = (run.folder / "logs" / f"build_{name}.log").read_text()
        compile_lines = [
            line for line in log.splitlines() if f"{name}.cpp" in line and " -c " in line
        ]
        assert len(compile_lines) == 2  # timed and counted
        assert "-Wl,-z,now" not in log
        for line in compile_lines:
            program, rest = re.search(r"(\S*/\S*\+\+) (.*)", line).groups()
            flags = [f for f in rest.split() if not f.startswith(("-I", "-D", "-M", "-o"))]
            commands.add((program, " ".join(f for f in flags if f.startswith("-") and f != "-c")))
    [(program, flags)] = commands
    assert all(flag in flags.split() for flag in AD6_FLAGS)
    assert f"Flags:      {flags}\n" in run.stdout
    version = subprocess.run(
        [program, "--version"], check=True, capture_output=True, text=True
    ).stdout
    assert f"Compiler:   {version.splitlines()[0]}\n" in run.stdout


def test_one_warm_up_five_passes_and_one_core(run_indexes, tmp_path):
    cores = tmp_path / "cores"
    run = run_indexes(index("probe", f'params = [{{ cores_file = "{cores}" }}]'))
    timed = run.process("probe", "timed")
    assert timed["warmup_passes"] == 1
    assert [len(q["pass_ns"]) for q in timed["query_sets"]] == [5, 5]
    assert all(ns > 0 for q in timed["query_sets"] for ns in q["pass_ns"])
    assert cores.read_text().split() == [str(timed["cpu"])]


def test_every_answer_of_every_pass_is_checked(run_indexes):
    key = int.from_bytes((SMALL / "point_20k.bin").read_bytes()[56 + 777 * 8 :][:8], "little")
    # A pass makes 20,000 lookups. Pass 0 is the warm-up, and pass 3 is wrong.
    faults = [
        '{ fault = "pass", first_wrong_lookup = 60000, last_wrong_lookup = 79999 }',
        f'{{ fault = "query", key = "{key}" }}',
        '{ fault = "silent" }',
        '{ fault = "counted" }',
    ]
    run = run_indexes(index("faulty", f"params = [{', '.join(faults)}]"))
    middle, query, silent, counted = run.summary["pairs"]
    for pair in run.summary["pairs"]:
        assert pair["outcome"] == "wrong_answer"
        assert "results" not in pair
    assert "passed" not in run.stdout
    # The first and third pass their only counted pass, so the timed process caught them.
    assert len(middle["process_results"]) == len(silent["process_results"]) == 3
    assert len(query["process_results"]) == len(counted["process_results"]) == 1
    assert query["failing_query"]["query"] == [key]
    assert silent["failing_query"]["actual"] == [2**64 - 1]
    assert ", got 18446744073709551615 (also the mark of an unwritten answer)\n" in run.stdout


def test_index_counters_carry_the_index_name(run_indexes):
    run = run_indexes(index("demo"))
    points, ranges = run.pair("demo")["results"]
    assert points["counters"]["demo_probes"] == 2 * 20_000
    assert ranges["counters"]["demo_probes"] == 2 * (2 * 10_000 - 6)
    [row] = run.rows("point_20k", "demo")
    assert "demo_probes=2" in row


def test_counters_that_differ_are_withheld(run_indexes):
    run = run_indexes(index("unstable"))
    pair = run.pair("unstable")
    assert pair["outcome"] == "passed"
    assert all("counters" not in result for result in pair["results"])
    [difference] = pair["counters_withheld"]
    assert (difference["query_set"], difference["counter"]) == ("point_20k", "unstable_noise")
    first, second = (
        run.process("unstable", step)["query_sets"][0]["counters"]["unstable_noise"]
        for step in ("counted_1", "counted_2")
    )
    assert (difference["first"], difference["second"]) == (first, second)

    [points] = [line for line in run.stdout.splitlines() if line.startswith("point_20k")]
    assert f"unstable_noise {first} and {second}" in points
    assert "withheld" in points
    [ranges] = run.rows("range_10k", "unstable")
    assert "withheld" in ranges
    assert float(ranges[5]) > 0


def test_cost_of_an_index(run_indexes):
    run = run_indexes(index("probe", "params = [{ build_ms = 200, allocate_bytes = 100000000 }]"))
    pair = run.pair("probe")
    assert pair["size_in_bytes"] == 123_456_789
    assert 200e6 <= pair["build_ns"] < 5e9
    assert 100e6 <= pair["peak_rss_bytes"] < 200e6
    [row] = run.rows("probe", "123,456,789")
    assert float(row[-2]) >= 200 and float(row[-1]) >= 100


def test_time_covers_the_lookups(run_indexes):
    run = run_indexes(index("probe", "params = [{ wait_ns = 2000 }]"))
    points, ranges = run.pair("probe")["results"]
    assert points["min_pass_ns"] >= 2000 * 20_000
    assert ranges["min_pass_ns"] >= 2 * 2000 * (10_000 - 6)
    [row] = run.rows("point_20k", "probe")
    assert float(row[6]) >= 2000


def test_optional_members(run_indexes):
    run = run_indexes(index("nodes", 'include_dirs = ["include"]'))
    pair = run.pair("nodes")
    assert pair["node"] == {"description": "the whole array", "bytes": 524288}
    points, ranges = pair["results"]
    # The custom range visits one node. The default would visit two.
    assert points["counters"]["node_accesses"] == 20_000
    assert ranges["counters"]["node_accesses"] == 10_000
    files = [("include/nodes_config.h", INDEXES / "include/nodes_config.h")]
    files += [("nodes.cpp", INDEXES / "nodes.cpp")]
    lines = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()} {n}\n" for n, p in files)
    assert pair["index"]["source_sha256"] == hashlib.sha256(lines.encode()).hexdigest()


def test_timed_library_has_no_counter_code(run_indexes, tmp_path):
    source = (INDEXES / "demo.cpp").read_text()
    without = re.sub(r"^ *counters\..*\n", "", source, flags=re.MULTILINE)
    assert without.count("\n") == source.count("\n") - 2
    run = run_indexes(index("demo"))
    timed = run.process("demo", "timed")
    assert all("counters" not in q for q in timed["query_sets"])
    assert all("pass_ns" not in q for q in run.process("demo", "counted_1")["query_sets"])

    job = json.loads(next((run.folder / "jobs").glob("*demo_timed.json")).read_text())
    library = job["plugin_path"]
    for name in (b"key_comparisons", b"node_accesses", b"probes"):
        assert name not in Path(library).read_bytes()
    assert b"key_comparisons" in Path(library).with_name("counted.so").read_bytes()

    # The same source with its counter calls deleted compiles to the same machine code.
    (tmp_path / "demo.cpp").write_text(without)
    compiler_flags = run.summary["pairs"][0]["origin"]["compiler_flags"].split()
    bare = tmp_path / "bare.so"
    command = [COMPILER, *compiler_flags, f"-I{REPOSITORY / 'include'}", "-shared"]
    subprocess.run([*command, tmp_path / "demo.cpp", "-o", bare], check=True)

    def code(path):
        out = subprocess.run(
            ["objdump", "-d", "--no-show-raw-insn", "--no-addresses", "-j", ".text", path],
            capture_output=True, text=True, check=True,
        ).stdout  # fmt: skip
        return out.split("Disassembly", 1)[1]

    assert code(bare) == code(library)


def test_a_changed_header_is_compiled_again(command, tmp_path):
    """A header next to the source is not in the checksum, but must not go stale."""
    shutil.copy(REPOSITORY / "examples" / "my_index.cpp", tmp_path)
    source = (tmp_path / "my_index.cpp").read_text()
    source = source.replace("#include <vector>", '#include <vector>\n#include "size.h"')
    source = source.replace("return last_keys_.size() * sizeof(uint64_t)", "return kSize")
    (tmp_path / "my_index.cpp").write_text(source)
    text = (REPOSITORY / "examples" / "experiment.toml").read_text()
    text = text.split('\n[[index]]\nname = "broken_index"')[0]
    text = text.replace("\n[[dataset]]", f'\n[run]\ncompiler = "{COMPILER}"\n\n[[dataset]]', 1)
    (tmp_path / "experiment.toml").write_text(text)
    for size in (11, 22):
        (tmp_path / "size.h").write_text(f"constexpr int kSize = {size};\n")
        run = command("run", "experiment.toml", cwd=tmp_path)
        assert run.pair("my_index")["size_in_bytes"] == size


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        ('name = "skip_list"', "is not a baseline of IndexLab (binary_search, btree)"),
        ('name = "absent"\nsources = ["absent.cpp"]', "no source file"),
        (index("demo", 'compiler = "x"'), "go together"),
        ('name = "binary_search"\ncounters = false', "is a baseline of IndexLab and has counters"),
        (index("demo", 'include_dirs = ["."]'), "contains the experiment"),
    ],
)
def test_a_mistake_in_the_experiment_stops_the_run(run_indexes, entry, message):
    run = run_indexes(entry)
    assert run.code == 1
    assert message in run.stderr
    assert run.stdout == ""
    assert "Traceback" not in run.stderr


def test_build_only_compiles(command, tmp_path):
    shutil.copytree(REPOSITORY / "examples", tmp_path, dirs_exist_ok=True)
    run = command("build", "experiment.toml", cwd=tmp_path)
    assert (run.code, run.stdout, run.folder) == (0, "", None)
    (tmp_path / "my_index.cpp").write_text("not C++")
    run = command("build", "experiment.toml", cwd=tmp_path)
    assert run.code == 1
    assert "my_index does not build" in run.stderr


def test_a_run_keeps_its_own_libraries(examples):
    """A later build may replace the shared ones while a run is still going."""
    for path in (examples.folder / "jobs").iterdir():
        library = Path(json.loads(path.read_text())["plugin_path"])
        assert library.is_relative_to(examples.folder) and library.is_file()


def test_sources_that_change_during_the_build_are_not_measured(home, tmp_path, monkeypatch):
    monkeypatch.setenv("INDEXLAB_HOME", str(home))
    shutil.copytree(REPOSITORY / "examples", tmp_path, dirs_exist_ok=True)

    def edit(message):
        if message == "Building my_index":
            with (tmp_path / "my_index.cpp").open("a") as file:
                file.write("// edited\n")

    built = build_experiment(tmp_path / "experiment.toml", edit)
    failures = {index.source.name: index.failure for index in built.indexes}
    assert failures == {
        "binary_search": None,
        "my_index": "the source changed during the build",
        "broken_index": None,
    }


def test_a_folder_without_write_access_gives_a_message(command, tmp_path):
    shutil.copytree(REPOSITORY / "examples", tmp_path, dirs_exist_ok=True)
    (tmp_path / "runs").write_text("a file where the folder should be")
    run = command("run", "experiment.toml", cwd=tmp_path)
    assert run.code == 1
    assert "Traceback" not in run.stderr and str(tmp_path / "runs") in run.stderr


@pytest.mark.parametrize(
    "member",
    [
        "indexlab_positions range(uint64_t low, uint64_t high) const { return {low, high}; }",
        "indexlab::NodeInfo node_info(int) const { return {}; }",
        'static constexpr const char* counter_names[] = {"probes"};',
    ],
)
def test_an_optional_member_of_the_wrong_shape_does_not_compile(tmp_path, member):
    source = (REPOSITORY / "examples" / "my_index.cpp").read_text()
    command = [COMPILER, "-std=c++20", "-fsyntax-only", "-DINDEXLAB_COUNTED"]
    command += [f"-I{REPOSITORY / 'include'}", tmp_path / "my_index.cpp"]
    for text, compiles in (
        (source, True),
        (source.replace(" public:", f" public:\n{member}"), False),
    ):
        (tmp_path / "my_index.cpp").write_text(text)
        result = subprocess.run(command, check=False, capture_output=True)
        assert (result.returncode == 0) == compiles
